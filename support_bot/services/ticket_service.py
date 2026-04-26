from __future__ import annotations

from uuid import uuid4

from support_bot.domain.enums import SenderType, TicketStatus
from support_bot.domain.models import Message, Ticket
from support_bot.storage.interface import IStorage


class TicketFactory:
    @staticmethod
    def create(user_id: int, topic: str, description: str) -> Ticket:
        if not description.strip():
            raise ValueError("Ticket description cannot be empty")

        return Ticket(
            id=str(uuid4()),
            user_id=user_id,
            operator_id=None,
            topic=topic.strip(),
            status=TicketStatus.NEW,
            priority=1,
            created_at=_now_iso(),
        )


class TicketService:
    def __init__(self, storage: IStorage, notifier: "Notifier | None" = None) -> None:
        self.storage = storage
        self.notifier = notifier

    async def create_ticket(self, user_id: int, topic: str, description: str) -> Ticket:
        ticket = TicketFactory.create(user_id=user_id, topic=topic, description=description)
        await self.storage.save_ticket(ticket)
        await self.add_message(ticket.id, SenderType.CLIENT, description)
        if self.notifier is not None:
            await self.notifier.notify_operator(ticket)
            await self.notifier.notify_admin(f"Новый тикет #{ticket.id[:8]}: {ticket.topic}")
        return ticket

    async def assign_operator(self, ticket_id: str, operator_id: int) -> Ticket | None:
        ticket = await self.storage.get_ticket(ticket_id)
        if ticket is None:
            return None

        old_status = ticket.status
        ticket.assign_operator(operator_id)
        await self.storage.save_ticket(ticket)
        await self._notify_status_changed(ticket, old_status)
        return ticket

    async def change_status(self, ticket_id: str, status: TicketStatus) -> Ticket | None:
        ticket = await self.storage.get_ticket(ticket_id)
        if ticket is None:
            return None

        old_status = ticket.status
        ticket.change_status(status)
        await self.storage.save_ticket(ticket)
        await self._notify_status_changed(ticket, old_status)
        return ticket

    async def close_ticket(self, ticket_id: str) -> Ticket | None:
        return await self.change_status(ticket_id, TicketStatus.CLOSED)

    async def add_message(
        self,
        ticket_id: str,
        sender_type: SenderType,
        content_text: str,
    ) -> Message:
        content = content_text.strip()
        if not content:
            raise ValueError("Message text cannot be empty")

        message = Message(
            id=str(uuid4()),
            ticket_id=ticket_id,
            sender_type=sender_type,
            content_text=content,
        )
        await self.storage.save_message(message)
        return message

    async def queue(self) -> list[Ticket]:
        tickets = await self.storage.list_tickets()
        return [
            ticket
            for ticket in tickets
            if ticket.status in {TicketStatus.NEW, TicketStatus.OPEN, TicketStatus.WAITING_OPERATOR}
        ]

    async def by_user(self, user_id: int) -> list[Ticket]:
        tickets = await self.storage.list_tickets()
        return sorted(
            [ticket for ticket in tickets if ticket.user_id == user_id],
            key=lambda ticket: ticket.created_at,
            reverse=True,
        )

    async def by_operator(self, operator_id: int) -> list[Ticket]:
        tickets = await self.storage.list_tickets()
        return sorted(
            [ticket for ticket in tickets if ticket.operator_id == operator_id],
            key=lambda ticket: ticket.created_at,
            reverse=True,
        )

    async def history(self, ticket_id: str) -> list[Message]:
        return await self.storage.list_messages_by_ticket(ticket_id)

    async def _notify_status_changed(self, ticket: Ticket, old_status: TicketStatus) -> None:
        if self.notifier is None or old_status == ticket.status:
            return
        await self.notifier.notify_user(ticket)
        await self.notifier.notify_admin(
            f"Тикет #{ticket.id[:8]} изменил статус: {old_status.value} -> {ticket.status.value}"
        )


def _now_iso() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat()


from support_bot.services.notifier import Notifier  # noqa: E402
