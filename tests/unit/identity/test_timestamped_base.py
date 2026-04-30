from src.infrastructure.database.core.orm import UserIdentityORM, UserORM
from src.shared.time import utc_now


def test_timestamp_columns_are_defined_on_user_model() -> None:
    created_at_col = UserORM.__table__.c.created_at
    updated_at_col = UserORM.__table__.c.updated_at

    assert created_at_col.default is not None
    assert callable(created_at_col.default.arg)
    assert created_at_col.default.arg.__name__ == utc_now.__name__
    assert created_at_col.default.arg.__module__ == utc_now.__module__
    assert created_at_col.nullable is False

    assert updated_at_col.default is not None
    assert callable(updated_at_col.default.arg)
    assert updated_at_col.default.arg.__name__ == utc_now.__name__
    assert updated_at_col.default.arg.__module__ == utc_now.__module__
    assert updated_at_col.onupdate is not None
    assert callable(updated_at_col.onupdate.arg)
    assert updated_at_col.onupdate.arg.__name__ == utc_now.__name__
    assert updated_at_col.onupdate.arg.__module__ == utc_now.__module__
    assert updated_at_col.nullable is False


def test_timestamp_columns_are_defined_on_user_identity_model() -> None:
    assert "created_at" in UserIdentityORM.__table__.c
    assert "updated_at" in UserIdentityORM.__table__.c
