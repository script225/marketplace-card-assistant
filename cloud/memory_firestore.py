"""Buyer memory in Firestore, for the cloud app: the same five methods as src.memory.BuyerMemory.

Container files don't survive a Cloud Run restart, so the SQLite file can't hold buyer
preferences there. Each visitor is one document in `buyer_profiles` (keyed by their session
id) with their past searches in its `queries` subcollection. Every document carries
`expires_at`; a Firestore TTL policy on that field deletes stored buyer data after
`keep_days` (set it once: see docs/deployment.md).
"""

from datetime import UTC, datetime, timedelta
from typing import Any


class FirestoreMemory:
    def __init__(self, client: Any = None, collection: str = "buyer_profiles", keep_days: int = 30):
        if client is None:
            from google.cloud import firestore  # only the cloud app needs it

            client = firestore.Client()
        self.db, self.collection, self.keep = client, collection, timedelta(days=keep_days)

    def _doc(self, session_id: str):
        return self.db.collection(self.collection).document(session_id)

    def _stamps(self) -> dict[str, datetime]:
        now = datetime.now(UTC)
        return {"updated_at": now, "expires_at": now + self.keep}

    def get_profile(self, session_id: str) -> dict[str, Any]:
        """Saved buyer defaults for a session ({} if none)."""
        snap = self._doc(session_id).get()
        if not snap.exists:
            return {}
        d = snap.to_dict() or {}
        updated = d.get("updated_at")
        return {
            "session_id": session_id,
            "budget": d.get("budget"),
            "persona": d.get("persona"),
            "preferred_sets": list(d.get("preferred_sets") or []),
            "preferred_condition": d.get("preferred_condition"),
            "updated_at": updated.isoformat() if hasattr(updated, "isoformat") else updated,
        }

    def save_profile(
        self,
        session_id: str,
        budget: float | None = None,
        persona: str | None = None,
        preferred_set: str | None = None,
        preferred_condition: str | None = None,
    ) -> dict[str, Any]:
        """Upsert buyer preferences, keeping saved values where the new ones are None."""
        old = self.get_profile(session_id)
        sets = list(old.get("preferred_sets", []))
        if preferred_set and preferred_set not in sets:
            sets.append(preferred_set)
        self._doc(session_id).set({
            "budget": budget if budget is not None else old.get("budget"),
            "persona": persona if persona is not None else old.get("persona"),
            "preferred_sets": sets,
            "preferred_condition": (preferred_condition if preferred_condition is not None
                                    else old.get("preferred_condition")),
            **self._stamps(),
        })  # fmt: skip
        return self.get_profile(session_id)

    def log_query(
        self,
        session_id: str,
        raw_query: str,
        parsed_dict: dict[str, Any] | None = None,
        top_pick_id: str | None = None,
    ) -> None:
        """Append a completed query to the visitor's history."""
        stamps = self._stamps()
        self._doc(session_id).collection("queries").add({
            "raw_query": raw_query,
            "parsed": parsed_dict,
            "top_pick_id": top_pick_id,
            "created_at": stamps["updated_at"],
            "expires_at": stamps["expires_at"],
        })  # fmt: skip

    def get_history(self, session_id: str, limit: int = 10) -> list[dict[str, Any]]:
        """The most recent queries for a session, newest first."""
        q = (self._doc(session_id).collection("queries")
             .order_by("created_at", direction="DESCENDING").limit(limit))  # fmt: skip
        out = []
        for snap in q.stream():
            d = snap.to_dict() or {}
            created = d.get("created_at")
            out.append({
                "raw_query": d.get("raw_query"),
                "parsed": d.get("parsed"),
                "top_pick_id": d.get("top_pick_id"),
                "created_at": created.isoformat() if hasattr(created, "isoformat") else created,
            })  # fmt: skip
        return out

    def reset(self, session_id: str) -> None:
        """Forget a session's profile and history."""
        doc = self._doc(session_id)
        for snap in doc.collection("queries").stream():
            snap.reference.delete()
        doc.delete()
