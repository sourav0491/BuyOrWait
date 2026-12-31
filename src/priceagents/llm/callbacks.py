import logging
import os
import time
from typing import Any
from uuid import UUID

from langchain_core.callbacks import AsyncCallbackHandler, BaseCallbackHandler
from langchain_core.outputs import ChatGeneration, LLMResult

from priceagents.config import RunSettings

logger = logging.getLogger(__name__)

# Approximate USD per 1,000,000 tokens: (input_rate, output_rate)
DEFAULT_MODEL_RATES: dict[str, tuple[float, float]] = {
    "gemini-2.5-flash": (0.15, 0.60),
    "gemini-2.5-pro": (1.25, 10.00),
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
}
FALLBACK_RATE: tuple[float, float] = (1.00, 4.00)


class BudgetExceededError(RuntimeError):
    """Raised when a single analysis run exceeds its configured USD cap."""


def _extract_token_usage(response: LLMResult) -> tuple[int, int]:
    """Read (input_tokens, output_tokens) from LangChain's LLMResult."""
    # 1. Preferred: standardized usage_metadata on AIMessage (LangChain v0.2+)
    for gen_list in response.generations:
        for gen in gen_list:
            if isinstance(gen, ChatGeneration):
                usage = getattr(gen.message, "usage_metadata", None)
                if isinstance(usage, dict):
                    return (
                        int(usage.get("input_tokens", 0)),
                        int(usage.get("output_tokens", 0)),
                    )

    # 2. Fallback: provider-specific llm_output["token_usage"]
    llm_output = response.llm_output or {}
    token_usage = llm_output.get("token_usage") or llm_output.get("usage") or {}
    in_tok = int(token_usage.get("prompt_tokens", token_usage.get("input_tokens", 0)))
    out_tok = int(token_usage.get("completion_tokens", token_usage.get("output_tokens", 0)))
    return in_tok, out_tok


class CostGuardCallback(AsyncCallbackHandler):
    """Tracks token usage, latency, and enforces a hard per-run USD cost cap."""

    def __init__(
        self,
        max_cost_usd: float,
        model_rates: dict[str, tuple[float, float]] | None = None,
    ) -> None:
        self.max_cost_usd = max_cost_usd
        self.model_rates = model_rates or DEFAULT_MODEL_RATES
        # why dictionaries?
        # Langgraph generates an unique ID what we call 
        # as run_id and invoke it into every llm call. 
        # In order to distinguish different metadata 
        # related to different LLM calls we need to store 
        # the details associated with every run_id - hence using dictionaries
        self._start_times: dict[UUID, float] = {}
        self._models: dict[UUID, str] = {}

        self.call_count: int = 0
        self.total_input_tokens: int = 0
        self.total_output_tokens: int = 0
        self.total_cost_usd: float = 0.0
        self.latencies_ms: dict[UUID, float] = {}

    async def on_llm_start(
        self,
        serialized: dict[str, Any],
        prompts: list[str],
        # everything after this would be interpreted by name not by position like run_id = '' 
        *,
        run_id: UUID,
        invocation_params: dict[str, Any] | None = None,
        # packs all extra parameter
        **kwargs: Any,
    ) -> None:
        self._start_times[run_id] = time.perf_counter()
        params = invocation_params or {}
        model_name = str(params.get("model") or params.get("model_name") or "unknown")
        self._models[run_id] = model_name

    async def on_llm_end(
        self,
        response: LLMResult,
        *,
        run_id: UUID,
        **kwargs: Any,
    ) -> None:
        start = self._start_times.pop(run_id, None)
        if start is not None:
            # time.perf_counter() -> monotonic timer, it can only moves in forward direction, 
            # generally used for calculating API latency
            self.latencies_ms[run_id] = (time.perf_counter() - start) * 1000.0

        model_name = self._models.pop(run_id, "unknown")
        in_tok, out_tok = _extract_token_usage(response)
        in_rate, out_rate = self.model_rates.get(model_name, FALLBACK_RATE)
        call_cost = (in_tok * in_rate + out_tok * out_rate) / 1_000_000.0

        self.call_count += 1
        self.total_input_tokens += in_tok
        self.total_output_tokens += out_tok
        self.total_cost_usd += call_cost

        logger.info(
            "llm_call_end model=%s in_tok=%d out_tok=%d cost_usd=%.6f total_usd=%.6f",
            model_name,
            in_tok,
            out_tok,
            call_cost,
            self.total_cost_usd,
        )

        if self.total_cost_usd > self.max_cost_usd:
            raise BudgetExceededError(
                f"Run cost ${self.total_cost_usd:.4f} exceeded cap ${self.max_cost_usd:.4f}"
            )


def build_run_callbacks(
    settings: RunSettings,
) -> tuple[CostGuardCallback, list[BaseCallbackHandler]]:
    """Build the default callback list for a run (CostGuard + optional Langfuse)."""
    cost_guard = CostGuardCallback(max_cost_usd=settings.max_run_cost_usd)
    handlers: list[BaseCallbackHandler] = [cost_guard]

    if os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"):
        try:
            from langfuse.callback import CallbackHandler as LangfuseHandler

            handlers.append(LangfuseHandler())
        except ImportError:
            logger.warning("LANGFUSE keys are set, but 'langfuse' package is not installed.")

    return cost_guard, handlers