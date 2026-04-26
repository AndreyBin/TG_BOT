from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, TypeVar

from .enums import OrderStatus, SenderType, TicketStatus, UserRole


EnumT = TypeVar("EnumT")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_datetime(value: datetime | str | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    raise TypeError("Expected datetime, ISO string, or None")


def _ensure_enum(enum_class: type[EnumT], value: EnumT | str) -> EnumT:
    if isinstance(value, enum_class):
        return value
    return enum_class(value)


@dataclass
class User:
    telegram_id: int
    username: str | None
    full_name: str
    phone: str | None
    role: UserRole = UserRole.GUEST
    created_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        self.role = _ensure_enum(UserRole, self.role)
        self.created_at = _ensure_datetime(self.created_at)

    def is_client(self) -> bool:
        return self.role == UserRole.CLIENT

    def is_operator(self) -> bool:
        return self.role == UserRole.OPERATOR

    def is_admin(self) -> bool:
        return self.role == UserRole.ADMIN


@dataclass
class Ticket:
    id: str
    user_id: int
    operator_id: int | None
    topic: str
    status: TicketStatus
    priority: int
    created_at: datetime
    closed_at: datetime | None = None

    def __post_init__(self) -> None:
        self.status = _ensure_enum(TicketStatus, self.status)
        self.created_at = _ensure_datetime(self.created_at)
        self.closed_at = _ensure_datetime(self.closed_at)

    def close(self) -> None:
        self.change_status(TicketStatus.CLOSED)

    def assign_operator(self, operator_id: int) -> None:
        self.operator_id = operator_id
        if self.status == TicketStatus.NEW:
            self.change_status(TicketStatus.IN_PROGRESS)

    def change_status(self, status: TicketStatus | str) -> None:
        self.status = _ensure_enum(TicketStatus, status)
        if self.status == TicketStatus.CLOSED:
            self.closed_at = _utc_now()
        else:
            self.closed_at = None


@dataclass
class Message:
    id: str
    ticket_id: str
    sender_type: SenderType
    content_text: str
    timestamp: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        self.sender_type = _ensure_enum(SenderType, self.sender_type)
        self.timestamp = _ensure_datetime(self.timestamp)


@dataclass
class FAQ:
    id: str
    question: str
    answer: str
    category: str
    keywords: List[str]

    def matches_query(self, query: str) -> bool:
        normalized_query = query.strip().lower()
        if not normalized_query:
            return False

        searchable_text = [self.question, self.answer, self.category, *self.keywords]
        return any(
            item.strip().lower() in normalized_query
            or normalized_query in item.strip().lower()
            for item in searchable_text
            if item.strip()
        )


@dataclass
class Order:
    id: str
    user_id: int
    order_number: str
    status: OrderStatus
    total_amount: float
    updated_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        self.status = _ensure_enum(OrderStatus, self.status)
        self.updated_at = _ensure_datetime(self.updated_at)


@dataclass
class Feedback:
    id: str
    ticket_id: str
    rating: int
    comment: str | None
    created_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        self.created_at = _ensure_datetime(self.created_at)
        if not 1 <= self.rating <= 5:
            raise ValueError("Feedback rating must be between 1 and 5")
