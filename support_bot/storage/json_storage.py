from __future__ import annotations

import json
import shutil
from dataclasses import asdict, is_dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Iterable, TypeVar

from support_bot.domain.models import FAQ, Feedback, Message, Order, Ticket, User
from support_bot.storage.interface import IStorage


ModelT = TypeVar("ModelT")


class JSONStorage(IStorage):
    FILES: dict[str, str] = {
        "users": "users.json",
        "tickets": "tickets.json",
        "messages": "messages.json",
        "faq": "faq.json",
        "orders": "orders.json",
        "feedback": "feedback.json",
    }

    MODELS: dict[str, type[Any]] = {
        "users": User,
        "tickets": Ticket,
        "messages": Message,
        "faq": FAQ,
        "orders": Order,
        "feedback": Feedback,
    }

    def __init__(self, data_dir: str | Path | None = None) -> None:
        self.data_dir = Path(data_dir) if data_dir else Path(__file__).parent / "data"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self._ensure_files()

    async def list_users(self) -> list[User]:
        return self._load_models("users", User)

    async def get_user(self, telegram_id: int) -> User | None:
        return self._find_one(await self.list_users(), lambda user: user.telegram_id == telegram_id)

    async def save_user(self, user: User) -> None:
        self._upsert("users", user, lambda item: item.get("telegram_id") == user.telegram_id)

    async def list_tickets(self) -> list[Ticket]:
        return self._load_models("tickets", Ticket)

    async def get_ticket(self, ticket_id: str) -> Ticket | None:
        return self._find_one(await self.list_tickets(), lambda ticket: ticket.id == ticket_id)

    async def save_ticket(self, ticket: Ticket) -> None:
        self._upsert("tickets", ticket, lambda item: item.get("id") == ticket.id)

    async def list_messages(self) -> list[Message]:
        return self._load_models("messages", Message)

    async def list_messages_by_ticket(self, ticket_id: str) -> list[Message]:
        messages = [
            message
            for message in await self.list_messages()
            if message.ticket_id == ticket_id
        ]
        return sorted(messages, key=lambda message: message.timestamp)

    async def save_message(self, message: Message) -> None:
        self._upsert("messages", message, lambda item: item.get("id") == message.id)

    async def list_faq(self) -> list[FAQ]:
        return self._load_models("faq", FAQ)

    async def get_faq(self, faq_id: str) -> FAQ | None:
        return self._find_one(await self.list_faq(), lambda faq: faq.id == faq_id)

    async def save_faq(self, faq: FAQ) -> None:
        self._upsert("faq", faq, lambda item: item.get("id") == faq.id)

    async def delete_faq(self, faq_id: str) -> None:
        items = self._read_collection("faq")
        self._write_collection("faq", [item for item in items if item.get("id") != faq_id])

    async def list_orders(self) -> list[Order]:
        return self._load_models("orders", Order)

    async def get_order_by_number(self, order_number: str) -> Order | None:
        normalized_number = order_number.strip().upper()
        return self._find_one(
            await self.list_orders(),
            lambda order: order.order_number.upper() == normalized_number,
        )

    async def save_order(self, order: Order) -> None:
        self._upsert("orders", order, lambda item: item.get("id") == order.id)

    async def list_feedback(self) -> list[Feedback]:
        return self._load_models("feedback", Feedback)

    async def save_feedback(self, feedback: Feedback) -> None:
        self._upsert("feedback", feedback, lambda item: item.get("id") == feedback.id)

    async def extend_feedback(self, feedback_items: Iterable[Feedback]) -> None:
        existing = self._read_collection("feedback")
        existing.extend(self._to_jsonable(item) for item in feedback_items)
        self._write_collection("feedback", existing)

    def _ensure_files(self) -> None:
        for file_name in self.FILES.values():
            path = self.data_dir / file_name
            if not path.exists():
                self._write_json(path, [])

    def _load_models(self, collection: str, model_class: type[ModelT]) -> list[ModelT]:
        try:
            return [model_class(**item) for item in self._read_collection(collection)]
        except (TypeError, ValueError, KeyError):
            path = self._path(collection)
            self._backup_corrupted(path)
            self._write_json(path, [])
            return []

    def _read_collection(self, collection: str) -> list[dict[str, Any]]:
        path = self._path(collection)
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            self._backup_corrupted(path)
            self._write_json(path, [])
            return []

        if not isinstance(raw, list):
            self._backup_corrupted(path)
            self._write_json(path, [])
            return []

        return [item for item in raw if isinstance(item, dict)]

    def _write_collection(self, collection: str, items: list[dict[str, Any]]) -> None:
        self._write_json(self._path(collection), items)

    def _upsert(
        self,
        collection: str,
        model: Any,
        predicate: Callable[[dict[str, Any]], bool],
    ) -> None:
        items = self._read_collection(collection)
        serialized = self._to_jsonable(model)

        for index, item in enumerate(items):
            if predicate(item):
                items[index] = serialized
                break
        else:
            items.append(serialized)

        self._write_collection(collection, items)

    def _path(self, collection: str) -> Path:
        return self.data_dir / self.FILES[collection]

    def _backup_corrupted(self, path: Path) -> None:
        backup_path = path.with_name(f"{path.name}.corrupted")
        counter = 1
        while backup_path.exists():
            backup_path = path.with_name(f"{path.name}.corrupted.{counter}")
            counter += 1
        shutil.copy2(path, backup_path)

    def _write_json(self, path: Path, value: Any) -> None:
        path.write_text(
            json.dumps(value, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _to_jsonable(self, value: Any) -> Any:
        if is_dataclass(value):
            return self._to_jsonable(asdict(value))
        if isinstance(value, dict):
            return {key: self._to_jsonable(item) for key, item in value.items()}
        if isinstance(value, list):
            return [self._to_jsonable(item) for item in value]
        if isinstance(value, Enum):
            return value.value
        if isinstance(value, datetime):
            return value.isoformat()
        return value

    @staticmethod
    def _find_one(items: Iterable[ModelT], predicate: Callable[[ModelT], bool]) -> ModelT | None:
        return next((item for item in items if predicate(item)), None)
