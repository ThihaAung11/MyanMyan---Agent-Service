from src.infrastructure.auth.password import Argon2PasswordHasher


def test_password_hash_verifies_original_password() -> None:
    hasher = Argon2PasswordHasher()

    password_hash = hasher.hash("strong-password")

    assert password_hash != "strong-password"
    assert hasher.verify("strong-password", password_hash)
    assert not hasher.verify("wrong-password", password_hash)
