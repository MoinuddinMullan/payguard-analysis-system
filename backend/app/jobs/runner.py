"""Background job executor for async imports, reports, and ML training (Master Prompt §7.6 & §1)."""

from __future__ import annotations

import multiprocessing
from concurrent.futures import Future, ProcessPoolExecutor, ThreadPoolExecutor
from typing import Any, Callable

_io_executor: ThreadPoolExecutor | None = None
_ml_executor: ProcessPoolExecutor | None = None


def get_io_executor() -> ThreadPoolExecutor:
    global _io_executor
    if _io_executor is None:
        _io_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="payguard-io")
    return _io_executor


def get_ml_executor() -> ProcessPoolExecutor:
    global _ml_executor
    if _ml_executor is None:
        ctx = multiprocessing.get_context("spawn")
        _ml_executor = ProcessPoolExecutor(max_workers=1, mp_context=ctx)
    return _ml_executor


def submit_io_job(fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Future[Any]:
    return get_io_executor().submit(fn, *args, **kwargs)


def submit_ml_job(fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Future[Any]:
    return get_ml_executor().submit(fn, *args, **kwargs)


def shutdown_executors() -> None:
    global _io_executor, _ml_executor
    if _io_executor is not None:
        _io_executor.shutdown(wait=False, cancel_futures=True)
        _io_executor = None
    if _ml_executor is not None:
        _ml_executor.shutdown(wait=False, cancel_futures=True)
        _ml_executor = None
