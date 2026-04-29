from enum import StrEnum


class CustomerChannel(StrEnum):
    WEB = "web"
    TELEGRAM = "telegram"
    FACEBOOK = "facebook"


class CustomerSessionStatus(StrEnum):
    ACTIVE = "active"
    CLOSED = "closed"
