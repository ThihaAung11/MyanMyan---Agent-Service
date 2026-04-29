from enum import StrEnum


class UserRole(StrEnum):
    PLATFORM_ADMIN = "platform_admin"
    BUSINESS_OWNER = "business_owner"
    BUSINESS_STAFF = "business_staff"


class AuthProvider(StrEnum):
    GOOGLE = "google"


class UserStatus(StrEnum):
    ACTIVE = "active"
    DISABLED = "disabled"
