
from app.core.security import hash_password, verify_password


def test_hash_password_returns_expected_format():
    password_hash = hash_password("RiskLens-Test-Password")

    parts = password_hash.split("$")

    assert len(parts) == 4
    assert parts[0] == "pbkdf2_sha256"
    assert int(parts[1]) == 600_000


def test_hash_password_uses_random_salt():
    first_hash = hash_password("RiskLens-Test-Password")
    second_hash = hash_password("RiskLens-Test-Password")

    assert first_hash != second_hash


def test_verify_password_accepts_correct_password():
    password_hash = hash_password("RiskLens-Test-Password")

    assert verify_password("RiskLens-Test-Password", password_hash) is True


def test_verify_password_rejects_incorrect_password():
    password_hash = hash_password("RiskLens-Test-Password")

    assert verify_password("Wrong-Password", password_hash) is False


def test_verify_password_rejects_invalid_hash():
    assert verify_password("Any-Password", "invalid-hash") is False


def test_verify_password_rejects_empty_password():
    assert verify_password("", "invalid-hash") is False
