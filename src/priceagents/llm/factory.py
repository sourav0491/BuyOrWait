from collections.abc import Sequence
from typing import Literal

import httpx
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import BaseMessage
from pydantic import BaseModel
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from priceagents.config import RunSettings

LLMTier = Literal["quick", "deep"]

# Transient network/timeout errors worth retrying automatically
TRANSIENT_ERRORS = (TimeoutError, ConnectionError, httpx.HTTPError)


def create_llm(
    settings: RunSettings,
    tier: LLMTier,
    # Sequence -> Python's way of saying read-only list or tuple
    callbacks: Sequence[BaseCallbackHandler] | None = None,
    # Sequence[BaseCallbackHandler] | None -> it is the type
    # = None -> default value
    temperature: float = 0.0,
) -> BaseChatModel:
    """Create a chat model for the requested tier ('quick' or 'deep')."""
    model_name = settings.quick_model if tier == "quick" else settings.deep_model
    cb_list = list(callbacks) if callbacks else None

    if settings.llm_provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model=model_name,
            temperature=temperature,
            callbacks=cb_list,
        )

    if settings.llm_provider == "openai":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=model_name,
            temperature=temperature,
            callbacks=cb_list,
        )

    if settings.llm_provider == "ollama":
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model=model_name,
            temperature=temperature,
            callbacks=cb_list,
        )

    raise ValueError(f"Unsupported llm_provider: {settings.llm_provider}")


# [T: BaseModel] -> python's way of using generics
# this function accpets a type which extends BaseModel 
# So, by using this feature, we can let it leverage multiple types, 
# while at the time same time providing some restictions by saying 
# we can only pass types which we are extending from BaseModel.

async def ainvoke_structured [T: BaseModel](
    llm: BaseChatModel,
    schema: type[T],
    messages: Sequence[BaseMessage],
    max_attempts: int = 3,
    min_wait_seconds: float = 0.5,
) -> T:
    """Invoke an LLM with structured Pydantic output and async exponential backoff."""
    structured_llm = llm.with_structured_output(schema)

    async for attempt in AsyncRetrying(
        stop=stop_after_attempt(max_attempts),
        wait=wait_exponential(multiplier=min_wait_seconds, max=8.0),
        retry=retry_if_exception_type(TRANSIENT_ERRORS),
        reraise=True,
    ):
        with attempt:
            result = await structured_llm.ainvoke(messages)
            return schema.model_validate(result)

    raise RuntimeError("Unreachable: AsyncRetrying always returns or raises.")