"""In-memory fake Firebase Auth & Firestore test doubles for deterministic offline tests."""

from __future__ import annotations

import copy
from typing import Any

from backend.integrations.firebase.auth import AuthenticatedPrincipal
from backend.integrations.firebase.exceptions import FirebaseAuthError


class FakeTokenVerifier:
    """Deterministic fake Firebase ID token verifier (never contacts production Firebase)."""

    def __init__(self, tokens: dict[str, AuthenticatedPrincipal] | None = None) -> None:
        self.tokens = tokens or {}
        self.errors: dict[str, FirebaseAuthError] = {}

    def verify_id_token(self, id_token: str) -> AuthenticatedPrincipal:
        if id_token in self.errors:
            raise self.errors[id_token]
        if id_token in self.tokens:
            return self.tokens[id_token]
        raise FirebaseAuthError("INVALID_TOKEN", "Invalid fake token.")


class _FakeSnapshot:
    def __init__(self, data: dict[str, Any] | None) -> None:
        self._data = copy.deepcopy(data)

    @property
    def exists(self) -> bool:
        return self._data is not None

    def to_dict(self) -> dict[str, Any] | None:
        return copy.deepcopy(self._data)


class _FakeDocRef:
    def __init__(self, store: dict[str, Any], doc_id: str) -> None:
        self._store = store
        self.id = doc_id

    def get(self, transaction: Any = None) -> _FakeSnapshot:
        return _FakeSnapshot(self._store["docs"].get(self.id))

    def set(self, data: dict[str, Any]) -> None:
        self._store["docs"][self.id] = copy.deepcopy(data)

    def update(self, updates: dict[str, Any]) -> None:
        if self.id not in self._store["docs"]:
            raise KeyError("Document does not exist")
        self._store["docs"][self.id].update(copy.deepcopy(updates))

    def collection(self, name: str) -> "_FakeCollection":
        sub = self._store["subs"].setdefault(self.id, {})
        col_store = sub.setdefault(name, {"docs": {}, "subs": {}})
        return _FakeCollection(col_store)


class _FakeQuery:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = docs

    def where(self, field: str, op: str, value: Any) -> "_FakeQuery":
        if op == "==":
            return _FakeQuery([d for d in self._docs if d.get(field) == value])
        return self

    def order_by(self, field: str, direction: str = "ASCENDING") -> "_FakeQuery":
        rev = str(direction).upper() == "DESCENDING"
        return _FakeQuery(sorted(self._docs, key=lambda d: d.get(field) or 0, reverse=rev))

    def limit(self, count: int) -> "_FakeQuery":
        return _FakeQuery(self._docs[:count])

    def stream(self):
        return [_FakeSnapshot(d) for d in self._docs]


class _FakeCollection:
    def __init__(self, store: dict[str, Any]) -> None:
        self._store = store

    def document(self, doc_id: str) -> _FakeDocRef:
        return _FakeDocRef(self._store, doc_id)

    def where(self, field: str, op: str, value: Any) -> _FakeQuery:
        return _FakeQuery(list(self._store["docs"].values())).where(field, op, value)

    def order_by(self, field: str, direction: str = "ASCENDING") -> _FakeQuery:
        return _FakeQuery(list(self._store["docs"].values())).order_by(field, direction)

    def limit(self, count: int) -> _FakeQuery:
        return _FakeQuery(list(self._store["docs"].values())).limit(count)


class _FakeTransaction:
    def set(self, ref: _FakeDocRef, data: dict[str, Any]) -> None:
        ref.set(data)

    def update(self, ref: _FakeDocRef, updates: dict[str, Any]) -> None:
        ref.update(updates)

    def run(self, fn):
        return fn(self)


class FakeFirestoreClient:
    """In-memory Firestore test double supporting collections, subcollections, and transactions."""

    def __init__(self) -> None:
        self._collections: dict[str, dict[str, Any]] = {}

    def collection(self, name: str) -> _FakeCollection:
        store = self._collections.setdefault(name, {"docs": {}, "subs": {}})
        return _FakeCollection(store)

    def transaction(self) -> _FakeTransaction:
        return _FakeTransaction()
