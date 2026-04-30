from sqlalchemy import CheckConstraint, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from src.infrastructure.database.base import TimestampedBase


class FileORM(TimestampedBase):
    __tablename__ = "files"
    __table_args__ = (
        UniqueConstraint("bucket", "path", name="uq_files_bucket_path"),
        CheckConstraint(
            "size_bytes IS NULL OR size_bytes >= 0",
            name="ck_files_size_bytes_non_negative",
        ),
        {"schema": "files"},
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("core.businesses.id", ondelete="CASCADE"),
        index=True,
    )
    bucket: Mapped[str] = mapped_column(String, nullable=False)
    path: Mapped[str] = mapped_column(String, nullable=False)
    mime_type: Mapped[str | None] = mapped_column(String, nullable=True)
    size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    uploaded_by_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("core.users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )


class FileLinkORM(TimestampedBase):
    __tablename__ = "file_links"
    __table_args__ = (
        UniqueConstraint(
            "file_id",
            "entity_type",
            "entity_id",
            "purpose",
            name="uq_file_links_file_entity_purpose",
        ),
        {"schema": "files"},
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("core.businesses.id", ondelete="CASCADE"),
        index=True,
    )
    file_id: Mapped[str] = mapped_column(
        ForeignKey("files.files.id", ondelete="CASCADE"),
        index=True,
    )
    entity_type: Mapped[str] = mapped_column(String, nullable=False, index=True)
    entity_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    purpose: Mapped[str] = mapped_column(String, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
