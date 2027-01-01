from pathlib import Path
from typing import Literal

from langchain_core.runnables import RunnableConfig
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class RunSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    # LLM tiers
    llm_provider: Literal["google", "openai", "ollama"] = "google"
    quick_model: str = "gemini-2.5-flash"
    deep_model: str = "gemini-2.5-pro"

    # Execution & safety bounds
    max_tool_rounds: int = Field(default=3, ge=1)
    max_debate_rounds: int = Field(default=1, ge=1)
    max_risk_rounds: int = Field(default=1, ge=1)
    max_run_cost_usd: float = Field(default=0.10, gt=0)
    interactive: bool = True  # False in backtests / headless runs

    # Local dev storage paths (replaced by Postgres/Redis on Day 31+)
    data_dir: Path = Path("data")
    cache_db_path: Path = Path("data/cache.db")
    memory_db_path: Path = Path("data/memory.db")
    checkpoint_db_path: Path = Path("data/checkpoints.db")


SETTINGS_KEY = "run_settings"


def make_runnable_config(
    settings: RunSettings,
    thread_id: str,
) -> RunnableConfig:
    """Attach immutable settings and thread_id to a LangGraph RunnableConfig."""
    return {
        "configurable": {
            "thread_id": thread_id,
            SETTINGS_KEY: settings,
        }
    }


def get_run_settings(config: RunnableConfig) -> RunSettings:
    """Extract per-run settings inside any LangGraph node."""
    configurable = config.get("configurable", {})
    settings = configurable.get(SETTINGS_KEY)
    if not isinstance(settings, RunSettings):
        raise ValueError("RunSettings missing from RunnableConfig['configurable']")
    return settings
