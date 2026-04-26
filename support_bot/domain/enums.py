from enum import Enum


class UserRole(str, Enum):
    GUEST = "guest"
    CLIENT = "client"
    OPERATOR = "operator"
    ADMIN = "admin"


class TicketStatus(str, Enum):
    NEW = "new"
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    WAITING_CLIENT = "waiting_client"
    WAITING_OPERATOR = "waiting_operator"
    CLOSED = "closed"


class OrderStatus(str, Enum):
    CREATED = "created"
    PAID = "paid"
    PROCESSING = "processing"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELED = "canceled"
    RETURNED = "returned"


class SenderType(str, Enum):
    CLIENT = "client"
    OPERATOR = "operator"
    ADMIN = "admin"
    SYSTEM = "system"
