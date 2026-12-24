"""Closed-loop load generator: N workers, each sends its next request as soon as the previous returns."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

from bench.client import RequestRecord


def warmup_and_window(concurrency: int) -> tuple[int, int]:
    """(warm-up requests, measured requests) for a concurrency level: (max(4, N), max(50, 4N))."""
    return max(4, concurrency), max(50, 4 * concurrency)


async def run_level(
    send: Callable[[int, bool], Awaitable[RequestRecord]],
    concurrency: int,
    n_warmup: int,
    n_measured: int,
) -> list[RequestRecord]:
    """Run ``n_warmup + n_measured`` requests with ``concurrency`` requests in flight at all times.

    A shared counter hands out request indices ``0 .. n_warmup + n_measured - 1``; indices below
    ``n_warmup`` are warm-up (``send(index, True)``). Records are returned sorted by index.
    ``send`` is expected never to raise (the client records failures); if it does, the remaining
    workers are cancelled and the exception propagates, as does cancellation of this coroutine.
    """
    total = n_warmup + n_measured
    lock = asyncio.Lock()
    next_index = 0
    records: list[RequestRecord] = []

    async def worker() -> None:
        nonlocal next_index
        while True:
            async with lock:
                if next_index >= total:
                    return
                index = next_index
                next_index += 1
            records.append(await send(index, index < n_warmup))

    workers = [asyncio.create_task(worker()) for _ in range(max(1, min(concurrency, total)))]
    try:
        await asyncio.gather(*workers)
    except BaseException:
        for w in workers:
            w.cancel()
        await asyncio.gather(*workers, return_exceptions=True)
        raise
    return sorted(records, key=lambda r: r.index)
