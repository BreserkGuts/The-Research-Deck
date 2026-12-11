"""In-process pub/sub broker for zero-latency SSE event delivery."""

import asyncio
import uuid
from collections import defaultdict
from contextlib import asynccontextmanager
from typing import Any


class RunEventBroker:
    """Broadcasts persisted RunEvent payloads to active SSE subscribers."""

    def __init__(self) -> None:
        self._subscribers: dict[uuid.UUID, set[asyncio.Queue[dict[str, Any]]]] = defaultdict(set)

    @asynccontextmanager
    async def subscribe(self, run_id: uuid.UUID):
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._subscribers[run_id].add(queue)
        try:
            yield queue
        finally:
            self._subscribers[run_id].discard(queue)
            if not self._subscribers[run_id]:
                self._subscribers.pop(run_id, None)

    async def publish(self, run_id: uuid.UUID, event_payload: dict[str, Any]) -> None:
        for queue in list(self._subscribers.get(run_id, ())):
            await queue.put(event_payload)


event_broker = RunEventBroker()
