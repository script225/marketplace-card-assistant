"""One chat, event board and lock per visitor, found by a cookie (the cloud web app).

The chats live in this process's memory, so the app runs as a single Cloud Run instance. A
session that sits idle for `idle_s` is closed when the next one is created; at most `limit`
are open at once, after which new visitors are told the demo is full.
"""

import re
import secrets
import threading
import time
from collections.abc import Callable
from typing import Any

SID = re.compile(r"[A-Za-z0-9_-]{32}")  # what secrets.token_urlsafe(24) makes


class Sessions:
    def __init__(self, make: Callable[[str], tuple[Any, Any]], idle_s: int = 1800, limit: int = 40):
        self.make, self.idle_s, self.limit = make, idle_s, limit  # make(sid) -> (board, chat)
        self._all: dict[str, list] = {}  # sid -> [last used, board, chat]
        self._lock = threading.Lock()

    def __len__(self) -> int:
        return len(self._all)

    def get(self, sid: str | None):
        """The visitor's (board, chat), or None if there is no such session."""
        with self._lock:
            found = self._all.get(sid or "")
            if not found:
                return None
            found[0] = time.monotonic()
            return found[1], found[2]

    def create(self, sid: str | None = None) -> str | None:
        """A new session's id, or None when the demo is full. A returning visitor whose chat
        expired keeps their old id, so their saved buyer preferences still match."""
        with self._lock:
            self._expire()
            if len(self._all) >= self.limit:
                return None
            if not (sid and SID.fullmatch(sid)) or sid in self._all:
                sid = secrets.token_urlsafe(24)
            board, chat = self.make(sid)
            self._all[sid] = [time.monotonic(), board, chat]
        chat.start()  # the greeting
        return sid

    def _expire(self) -> None:
        old = time.monotonic() - self.idle_s
        for sid in [s for s, x in self._all.items() if x[0] < old]:
            _, board, _chat = self._all.pop(sid)
            board.close()
