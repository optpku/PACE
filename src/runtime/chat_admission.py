"""Share an API account's request slots across local PACE processes."""

from __future__ import annotations

import fcntl
import hashlib
import os
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit


def _account_directory(url: str, key: str) -> Path:
    parsed = urlsplit(url)
    account = hashlib.sha256(f"{parsed.netloc.lower()}\n{key}".encode()).hexdigest()
    cache = Path(os.environ.get(
        "PACE_RESPONSES_ADMISSION_DIR", str(Path(tempfile.gettempdir()) / "pace-chat-admission"),
    ))
    return cache / account


def request_limit(url: str = "", key: str = "") -> int:
    configured = os.environ.get("PACE_RESPONSES_MAX_CONCURRENT_REQUESTS")
    if configured is None and url and key:
        try:
            configured = (_account_directory(url, key) / "limit").read_text()
        except FileNotFoundError:
            pass
    limit = int(configured or "0")
    if limit < 0:
        raise ValueError("PACE_RESPONSES_MAX_CONCURRENT_REQUESTS must be nonnegative")
    return limit


def _wait(remaining):
    timeout = remaining()
    time.sleep(0.05 if timeout is None else min(0.05, timeout))


@contextmanager
def request_slot(url: str, key: str, *, remaining):
    limit = request_limit(url, key)
    if limit == 0:
        yield
        return
    directory = _account_directory(url, key)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    slot = None
    try:
        # A waiting request holds the entrance lock until a slot is free, so
        # an active worker cannot repeatedly bypass all waiting runs.
        with (directory / "entrance.lock").open("a+b") as entrance:
            while True:
                remaining()
                try:
                    fcntl.flock(entrance, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    _wait(remaining)
            try:
                limit_path = directory / "limit"
                if not limit_path.exists() or limit_path.read_text() != str(limit):
                    temporary = directory / "limit.tmp"
                    temporary.write_text(str(limit))
                    temporary.replace(limit_path)
                while slot is None:
                    remaining()
                    for index in range(limit):
                        candidate = (directory / f"slot-{index}.lock").open("a+b")
                        try:
                            fcntl.flock(candidate, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        except BlockingIOError:
                            candidate.close()
                        except BaseException:
                            candidate.close()
                            raise
                        else:
                            slot = candidate
                            break
                    if slot is None:
                        _wait(remaining)
            finally:
                fcntl.flock(entrance, fcntl.LOCK_UN)
        remaining()
        yield
    finally:
        # The OS also releases these locks if the owning process exits.
        if slot is not None:
            slot.close()
