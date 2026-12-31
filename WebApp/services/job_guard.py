"""Single-process admission guard for WebApp background jobs."""

import threading


CONFLICT_ERROR = "Another job is already running"
WORKSPACE_CONFLICT_ERROR = "Cannot change workspace while a job is running"

_lock = threading.Lock()
_active: dict[object, str] = {}


def try_reserve(kind: str) -> object | None:

    token = object()
    with _lock:
        if _active:
            return None
        _active[token] = kind
        return token


def release(token: object) -> None:

    with _lock:
        _active.pop(token, None)


def active_job() -> str | None:
    with _lock:
        return next(iter(_active.values()), None)
