"""Simulated streaming with an async generator (exercise 6). No network."""
import asyncio
from dataclasses import dataclass
from typing import Optional

from errors import StreamInterrupted


async def fake_stream(chunks=("Hello", ", ", "world"), interrupt_after=None, delay=0.0):
    """Yield text chunks; optionally raise StreamInterrupted after N chunks."""
    for index, chunk in enumerate(chunks):
        if interrupt_after is not None and index >= interrupt_after:
            raise StreamInterrupted(f"Stream interrupted after {index} chunk(s)")
        if delay:
            await asyncio.sleep(delay)
        yield chunk


@dataclass
class StreamResult:
    text: str
    complete: bool
    error: Optional[str] = None


async def collect(stream):
    """Combine chunks. An interrupted stream returns the partial text instead of raising."""
    parts = []
    try:
        async for chunk in stream:
            parts.append(chunk)
    except StreamInterrupted as exc:
        return StreamResult("".join(parts), False, str(exc))
    return StreamResult("".join(parts), True, None)
