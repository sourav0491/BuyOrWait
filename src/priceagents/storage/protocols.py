from datetime import date
from typing import Any, Protocol


class CacheStore(Protocol):
    """Key-value TTL cache (SQLite locally -> Redis in production)."""

    async def get(self, key: str) -> str | None: ...

    async def set(self, key: str, value: str, ttl_seconds: int) -> None: ...


class DecisionStore(Protocol):
    """Persistent log of past verdicts and learned lessons (SQLite -> Postgres)."""

    async def save_decision(self, record: dict[str, Any]) -> str: ...

    async def get_pending_decisions(self, current_date: date) -> list[dict[str, Any]]: ...

    async def mark_settled(self, decision_id: str, outcome: dict[str, Any]) -> None: ...

    async def save_lesson(self, product_id: str, category: str, lesson: str) -> None: ...

    async def get_lessons(self, product_id: str, category: str, limit: int = 5) -> list[str]: ...


class EventPublisher(Protocol):
    """Publishes live stage updates (in-memory SSE locally -> Redis Pub/Sub + Push in prod)."""

    async def publish(self, job_id: str, event_type: str, payload: dict[str, Any]) -> None: ...
