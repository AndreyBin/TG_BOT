from abc import ABC, abstractmethod
from typing import Iterable

from support_bot.domain.models import FAQ, Feedback, Message, Order, Ticket, User


class IStorage(ABC):
    @abstractmethod
    async def list_users(self) -> list[User]:
        raise NotImplementedError

    @abstractmethod
    async def get_user(self, telegram_id: int) -> User | None:
        raise NotImplementedError

    @abstractmethod
    async def save_user(self, user: User) -> None:
        raise NotImplementedError

    @abstractmethod
    async def list_tickets(self) -> list[Ticket]:
        raise NotImplementedError

    @abstractmethod
    async def get_ticket(self, ticket_id: str) -> Ticket | None:
        raise NotImplementedError

    @abstractmethod
    async def save_ticket(self, ticket: Ticket) -> None:
        raise NotImplementedError

    @abstractmethod
    async def list_messages(self) -> list[Message]:
        raise NotImplementedError

    @abstractmethod
    async def list_messages_by_ticket(self, ticket_id: str) -> list[Message]:
        raise NotImplementedError

    @abstractmethod
    async def save_message(self, message: Message) -> None:
        raise NotImplementedError

    @abstractmethod
    async def list_faq(self) -> list[FAQ]:
        raise NotImplementedError

    @abstractmethod
    async def get_faq(self, faq_id: str) -> FAQ | None:
        raise NotImplementedError

    @abstractmethod
    async def save_faq(self, faq: FAQ) -> None:
        raise NotImplementedError

    @abstractmethod
    async def delete_faq(self, faq_id: str) -> None:
        raise NotImplementedError

    @abstractmethod
    async def list_orders(self) -> list[Order]:
        raise NotImplementedError

    @abstractmethod
    async def get_order_by_number(self, order_number: str) -> Order | None:
        raise NotImplementedError

    @abstractmethod
    async def save_order(self, order: Order) -> None:
        raise NotImplementedError

    @abstractmethod
    async def list_feedback(self) -> list[Feedback]:
        raise NotImplementedError

    @abstractmethod
    async def save_feedback(self, feedback: Feedback) -> None:
        raise NotImplementedError

    @abstractmethod
    async def extend_feedback(self, feedback_items: Iterable[Feedback]) -> None:
        raise NotImplementedError
