from __future__ import annotations

from dataclasses import dataclass

from wellness.handlers.guard import extract_chat_id, is_owner_chat


@dataclass
class FakeChat:
    id: int


@dataclass
class FakeUser:
    username: str


@dataclass
class FakeUpdate:
    effective_chat: FakeChat
    effective_user: FakeUser


def test_extract_chat_id_returns_effective_chat_id() -> None:
    update = FakeUpdate(effective_chat=FakeChat(id=123), effective_user=FakeUser(username="owner"))
    assert extract_chat_id(update) == 123


def test_is_owner_chat_allows_only_matching_chat_id() -> None:
    owner_update = FakeUpdate(effective_chat=FakeChat(id=123), effective_user=FakeUser(username="o"))
    stranger_update = FakeUpdate(effective_chat=FakeChat(id=999), effective_user=FakeUser(username="x"))

    assert is_owner_chat(owner_update, 123) is True
    assert is_owner_chat(stranger_update, 123) is False
