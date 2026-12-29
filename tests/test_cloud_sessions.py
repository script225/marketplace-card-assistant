"""The cloud web app (phase 1): one chat per visitor, limits, and Firestore buyer memory."""

import json
import os
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

os.environ.setdefault("DEMO_OFFLINE", "1")  # before cloud.app is imported: no API calls

from cloud import app as demo
from cloud.memory_firestore import FirestoreMemory
from cloud.sessions import Sessions
from src.ui import cookie_id, make_handler


@pytest.fixture
def site():
    sessions = Sessions(demo.make, limit=3)
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(None, None, sessions))
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}", sessions
    server.shutdown()
    server.server_close()


def call(url, data=None, sid=None):
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data else None)
    if sid:
        req.add_header("Cookie", f"sid={sid}")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()


def visit(base):
    code, headers, _ = call(base + "/")
    assert code == 200
    return cookie_id(headers["Set-Cookie"])


def chat_text(base, sid):
    for _ in range(100):  # wait for the worker thread to finish the turn
        state = json.loads(call(base + "/api/state", sid=sid)[2])
        if not state["busy"]:
            break
        time.sleep(0.1)
    return " ".join(e.get("text", "") for e in state["events"] if e["kind"] == "chat")


def test_two_visitors_see_only_their_own_chat(site):
    base, sessions = site
    a, b = visit(base), visit(base)
    assert a and b and a != b and len(sessions) == 2
    assert call(base + "/api/send", {"text": "Base Set Mewtwo under $50"}, a)[0] == 202
    assert call(base + "/api/send", {"text": "Charizard ex from 151 under $125"}, b)[0] == 202
    seen_a, seen_b = chat_text(base, a), chat_text(base, b)
    assert "Mewtwo" in seen_a and "Charizard" not in seen_a
    assert "Charizard" in seen_b and "Mewtwo" not in seen_b


def test_unknown_session_and_full_demo(site):
    base, _sessions = site
    assert call(base + "/api/state", sid="x" * 32)[0] == 401
    assert call(base + "/api/send", {"text": "hi"}, "nope")[0] == 401
    for _ in range(3):
        visit(base)
    assert call(base + "/")[0] == 503  # limit=3
    assert call(base + "/healthz")[0] == 200


def test_returning_visitor_keeps_their_id(site):
    base, _sessions = site
    old = "A" * 32
    code, headers, _ = call(base + "/", sid=old)  # the chat expired, the cookie didn't
    assert code == 200 and cookie_id(headers["Set-Cookie"]) == old
    code, headers, _ = call(base + "/", sid=old)  # a live session: no new cookie
    assert code == 200 and headers.get("Set-Cookie") is None


def test_turn_limit_survives_new_chat(monkeypatch):
    monkeypatch.setattr(demo, "MAX_TURNS", 2)
    _, chat = demo.make("B" * 32)
    chat.start()
    assert chat._allowed() and chat._allowed()
    chat.new_chat()
    ok, why = chat.submit("one more")
    assert not ok and "limit" in why
    ok, why = chat.submit_audio(b"x", "audio/webm", 31)
    assert not ok and "30 seconds" in why


def test_idle_sessions_are_closed():
    made = []

    def make(sid):
        board, chat = demo.make(sid)
        made.append(board)
        return board, chat

    s = Sessions(make, idle_s=0, limit=1)
    first = s.create()
    time.sleep(0.01)
    second = s.create()  # the idle first one is closed to make room
    assert second and second != first and s.get(first) is None and made[0].closed


# ---------------------------------------------------------------- Firestore buyer memory


class FakeSnap:
    def __init__(self, ref, data):
        self.reference, self._data = ref, data
        self.exists = data is not None

    def to_dict(self):
        return dict(self._data) if self._data is not None else None


class FakeDoc:
    def __init__(self, store, path):
        self.store, self.path = store, path

    def get(self):
        return FakeSnap(self, self.store.get(self.path))

    def set(self, data):
        self.store[self.path] = dict(data)

    def delete(self):
        self.store.pop(self.path, None)

    def collection(self, name):
        return FakeCollection(self.store, self.path + "/" + name)


class FakeCollection:
    def __init__(self, store, path, order=None, n=None):
        self.store, self.path, self.order, self.n = store, path, order, n

    def document(self, name):
        return FakeDoc(self.store, self.path + "/" + name)

    def add(self, data):
        self.store[f"{self.path}/{len(self.store)}"] = dict(data)

    def order_by(self, field, direction="ASCENDING"):
        return FakeCollection(self.store, self.path, (field, direction == "DESCENDING"), self.n)

    def limit(self, n):
        return FakeCollection(self.store, self.path, self.order, n)

    def stream(self):
        prefix = self.path + "/"
        rows = [(k, v) for k, v in self.store.items()
                if k.startswith(prefix) and "/" not in k[len(prefix):]]  # fmt: skip
        if self.order:
            rows.sort(key=lambda kv: kv[1][self.order[0]], reverse=self.order[1])
        return [FakeSnap(FakeDoc(self.store, k), v) for k, v in rows[: self.n]]


class FakeClient:
    def __init__(self):
        self.store = {}

    def collection(self, name):
        return FakeCollection(self.store, name)


def test_firestore_memory_matches_sqlite_behaviour():
    mem = FirestoreMemory(client=FakeClient())
    assert mem.get_profile("s1") == {}
    mem.save_profile("s1", budget=60, preferred_set="Base Set")
    p = mem.save_profile("s1", persona="cautious_buyer", preferred_set="151")
    assert p["budget"] == 60 and p["persona"] == "cautious_buyer"
    assert p["preferred_sets"] == ["Base Set", "151"]
    mem.log_query("s1", "Base Set Mewtwo", {"card_name": "Mewtwo"}, "S01")
    mem.log_query("s1", "Blastoise", None, None)
    hist = mem.get_history("s1")
    assert [h["raw_query"] for h in hist] == ["Blastoise", "Base Set Mewtwo"]
    assert mem.get_history("s2") == []
    mem.reset("s1")
    assert mem.get_profile("s1") == {} and mem.get_history("s1") == []
