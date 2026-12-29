"""The public web app: `python -m cloud.app`. One chat per visitor, on the port Cloud Run gives.

The same page and agents as `python -m src --ui`, with what a public demo needs on top:
a chat per visitor (cloud/sessions.py), buyer memory in Firestore (FIRESTORE=1), the tools
over MCP (MCP_URL, cloud/tools_client.py), saved sample listings only (never a live scrape),
and limits on how much one visitor can send.

    DEMO_OFFLINE=1 python -m cloud.app     # no API keys: rule-based stand-ins for the LLM
"""

import os
from http.server import ThreadingHTTPServer

from cloud.sessions import Sessions
from src.config import load_config
from src.graph import ChatSession, build_graph
from src.llm import make_llm
from src.memory import BuyerMemory
from src.pipeline import load_data
from src.ui import BrowserChat, CardDetails, LiveBoard, PageVoice, make_handler, run_info

MAX_TURNS = int(os.getenv("DEMO_MAX_TURNS", "20"))  # messages per visitor, New chat included
MAX_CHARS = 500  # per typed message
MAX_SECONDS = 30  # per spoken message
MAX_VISITORS = int(os.getenv("DEMO_MAX_VISITORS", "40"))  # open chats at once

cfg = load_config()
cfg["merchant"]["live"] = False  # never scrape from the public demo
cfg["dialogue"]["save_summary"] = False  # no chat files in the container
offline = os.getenv("DEMO_OFFLINE") == "1"
llm = make_llm(cfg, "offline" if offline else None)
data = load_data(cfg)
if os.getenv("FIRESTORE") == "1":
    from cloud.memory_firestore import FirestoreMemory

    memory = FirestoreMemory()
else:
    memory = BuyerMemory("/tmp/buyer.sqlite")  # lost on restart: local runs only
app = build_graph(cfg, memory=memory, llm=llm, data=data)
details = CardDetails(cfg, offline=offline)
voice = None
if os.getenv("GROQ_API_KEY") and not offline:
    names = {x.card_name for x in data.listings} | {x.set_name for x in data.listings if x.set_name}
    voice = PageVoice(cfg, names=sorted(names))  # shared: it holds no chat state


class DemoChat(BrowserChat):
    """A visitor's chat, with a limit on turns and on the size of each message."""

    turns = 0

    def _allowed(self) -> bool:
        self.turns += 1
        return self.turns <= MAX_TURNS

    def submit(self, text: str) -> tuple[bool, str]:
        if not self._allowed():
            return False, "this demo chat has reached its limit"
        return super().submit(str(text)[:MAX_CHARS])

    def submit_audio(self, audio: bytes, mime: str, seconds: float | None) -> tuple[bool, str]:
        if (seconds or 0) > MAX_SECONDS:
            return False, f"please keep it under {MAX_SECONDS} seconds"
        if not self._allowed():
            return False, "this demo chat has reached its limit"
        return super().submit_audio(audio, mime, seconds)

    def new_chat(self) -> tuple[bool, str]:
        used = self.turns
        done = super().new_chat()
        self.turns = used  # New chat doesn't reset the limit
        return done


def make(sid: str) -> tuple[LiveBoard, DemoChat]:
    """A new visitor's board and chat. The session id is also their buyer-memory key."""
    info = run_info(cfg, data, llm, "typed", mic=voice is not None)
    board = LiveBoard(cfg, data, details, info=info)
    return board, DemoChat(ChatSession(app, sid, cfg, llm=llm), board, voice)


sessions = Sessions(make, limit=MAX_VISITORS)


def main() -> None:
    port = int(os.getenv("PORT", "8080"))
    server = ThreadingHTTPServer(("0.0.0.0", port), make_handler(None, None, sessions))
    server.daemon_threads = True
    print(f"model: {llm.label} | listings: {len(data.listings)} | port {port}", flush=True)
    if voice:
        voice.warm_up()
    server.serve_forever()


if __name__ == "__main__":
    main()
