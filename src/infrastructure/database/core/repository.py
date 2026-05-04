from datetime import timedelta
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.domains.identity.ports import PasswordHasher
from src.infrastructure.database.core.orm import (
    BusinessMembershipORM,
    BusinessORM,
    EmailOtpORM,
    PasswordCredentialORM,
    PasswordResetTokenORM,
    PendingRegistrationORM,
    UserORM,
)
from src.shared.time import utc_now


class CoreRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_user_profile(self, user_id: str) -> UserORM | None:
        result = await self.session.execute(select(UserORM).where(UserORM.id == user_id))
        return result.scalar_one_or_none()

    async def update_user_full_name(self, user_id: str, full_name: str | None) -> UserORM | None:
        user = await self.get_user_profile(user_id)
        if user is None:
            return None
        user.full_name = full_name
        await self.session.flush()
        return user

    async def create_business_for_owner(
        self,
        *,
        owner_user_id: str,
        name: str,
        slug: str,
        timezone: str,
        default_language: str,
    ) -> tuple[BusinessORM, BusinessMembershipORM]:
        business = BusinessORM(
            id=str(uuid4()),
            name=name,
            slug=slug,
            timezone=timezone,
            default_language=default_language,
            status="active",
        )
        self.session.add(business)
        await self.session.flush()

        membership = BusinessMembershipORM(
            id=str(uuid4()),
            business_id=business.id,
            user_id=owner_user_id,
            role="business_owner",
        )
        self.session.add(membership)
        await self.session.flush()
        return business, membership

    async def get_business(self, business_id: str) -> BusinessORM | None:
        result = await self.session.execute(
            select(BusinessORM).where(BusinessORM.id == business_id).limit(1)
        )
        return result.scalar_one_or_none()

    async def get_business_by_slug(self, slug: str) -> BusinessORM | None:
        result = await self.session.execute(
            select(BusinessORM).where(BusinessORM.slug == slug).limit(1)
        )
        return result.scalar_one_or_none()

    async def get_user_membership(
        self,
        *,
        business_id: str,
        user_id: str,
    ) -> BusinessMembershipORM | None:
        result = await self.session.execute(
            select(BusinessMembershipORM)
            .where(
                BusinessMembershipORM.business_id == business_id,
                BusinessMembershipORM.user_id == user_id,
            )
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def get_first_user_business(
        self,
        *,
        user_id: str,
    ) -> tuple[BusinessORM, BusinessMembershipORM] | None:
        result = await self.session.execute(
            select(BusinessORM, BusinessMembershipORM)
            .join(
                BusinessMembershipORM,
                BusinessMembershipORM.business_id == BusinessORM.id,
            )
            .where(BusinessMembershipORM.user_id == user_id)
            .order_by(BusinessMembershipORM.created_at.asc())
            .limit(1)
        )
        row = result.one_or_none()
        if row is None:
            return None
        return row[0], row[1]

    async def update_business(
        self,
        business: BusinessORM,
        *,
        name: str | None = None,
        timezone: str | None = None,
        default_language: str | None = None,
        status: str | None = None,
    ) -> BusinessORM:
        if name is not None:
            business.name = name
        if timezone is not None:
            business.timezone = timezone
        if default_language is not None:
            business.default_language = default_language
        if status is not None:
            business.status = status
        await self.session.flush()
        return business


class SqlAlchemyOtpStore:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_pending_registration(
        self,
        *,
        email: str,
        full_name: str | None,
        password_hash: str,
        expires_minutes: int,
    ) -> None:
        normalized_email = email.lower()
        existing = await self.get_pending_registration(email=normalized_email)
        if existing is not None:
            existing.full_name = full_name
            existing.password_hash = password_hash
            existing.status = "pending"
            existing.expires_at = utc_now() + timedelta(minutes=expires_minutes)
            existing.completed_at = None
        else:
            self.session.add(
                PendingRegistrationORM(
                    id=str(uuid4()),
                    email=normalized_email,
                    full_name=full_name,
                    password_hash=password_hash,
                    status="pending",
                    expires_at=utc_now() + timedelta(minutes=expires_minutes),
                    completed_at=None,
                )
            )
        await self.session.flush()

    async def get_pending_registration(self, *, email: str) -> PendingRegistrationORM | None:
        result = await self.session.execute(
            select(PendingRegistrationORM)
            .where(
                PendingRegistrationORM.email == email.lower(),
                PendingRegistrationORM.status == "pending",
                PendingRegistrationORM.completed_at.is_(None),
                PendingRegistrationORM.expires_at > utc_now(),
            )
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def complete_pending_registration(self, *, email: str) -> None:
        pending = await self.get_pending_registration(email=email)
        if pending is None:
            return
        pending.status = "completed"
        pending.completed_at = utc_now()
        await self.session.flush()

    async def create_email_otp(
        self,
        *,
        email: str,
        purpose: str,
        otp_hash: str,
        expires_minutes: int,
    ) -> None:
        self.session.add(
            EmailOtpORM(
                id=str(uuid4()),
                email=email.lower(),
                purpose=purpose,
                otp_hash=otp_hash,
                expires_at=utc_now() + timedelta(minutes=expires_minutes),
                used_at=None,
            )
        )
        await self.session.flush()

    async def verify_email_otp(
        self,
        *,
        email: str,
        purpose: str,
        otp_code: str,
        password_hasher: PasswordHasher,
    ) -> bool:
        result = await self.session.execute(
            select(EmailOtpORM)
            .where(
                EmailOtpORM.email == email.lower(),
                EmailOtpORM.purpose == purpose,
                EmailOtpORM.used_at.is_(None),
                EmailOtpORM.expires_at > utc_now(),
            )
            .order_by(EmailOtpORM.created_at.desc())
            .limit(1)
        )
        otp = result.scalar_one_or_none()
        if otp is None:
            return False
        if not password_hasher.verify(otp_code, otp.otp_hash):
            return False

        otp.used_at = utc_now()
        await self.session.flush()
        return True

    async def get_user_id_by_email(self, *, email: str) -> str | None:
        result = await self.session.execute(
            select(UserORM.id).where(UserORM.email == email.lower()).limit(1)
        )
        return result.scalar_one_or_none()

    async def create_password_reset_token(
        self,
        *,
        user_id: str,
        token_hash: str,
        expires_minutes: int,
    ) -> None:
        self.session.add(
            PasswordResetTokenORM(
                id=str(uuid4()),
                user_id=user_id,
                token_hash=token_hash,
                expires_at=utc_now() + timedelta(minutes=expires_minutes),
                used_at=None,
            )
        )
        await self.session.flush()

    async def verify_password_reset_token(
        self,
        *,
        reset_token: str,
        password_hasher: PasswordHasher,
    ) -> str | None:
        result = await self.session.execute(
            select(PasswordResetTokenORM)
            .where(
                PasswordResetTokenORM.used_at.is_(None),
                PasswordResetTokenORM.expires_at > utc_now(),
            )
            .order_by(PasswordResetTokenORM.created_at.desc())
        )
        for row in result.scalars().all():
            if password_hasher.verify(reset_token, row.token_hash):
                row.used_at = utc_now()
                await self.session.flush()
                return row.user_id
        return None

    async def update_password(self, *, user_id: str, password_hash: str) -> None:
        result = await self.session.execute(
            select(PasswordCredentialORM).where(PasswordCredentialORM.user_id == user_id).limit(1)
        )
        credential = result.scalar_one_or_none()
        if credential is None:
            self.session.add(
                PasswordCredentialORM(
                    id=str(uuid4()),
                    user_id=user_id,
                    password_hash=password_hash,
                )
            )
        else:
            credential.password_hash = password_hash
        await self.session.flush()
