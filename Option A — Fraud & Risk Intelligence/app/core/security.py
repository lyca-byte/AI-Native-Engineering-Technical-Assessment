
import hashlib
import hmac
import secrets


# Password hashing configuration.
PASSWORD_HASH_ALGORITHM = "pbkdf2_sha256"
PASSWORD_HASH_ITERATIONS = 600_000
PASSWORD_SALT_LENGTH = 16


def hash_password(password: str) -> str:
    """
    Hash a password using PBKDF2-HMAC-SHA256.

    The returned format is:
    algorithm$iterations$salt$hash
    """

    if not isinstance(password, str) or not password:
        raise ValueError("Password must not be empty.")

    salt = secrets.token_bytes(PASSWORD_SALT_LENGTH)

    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PASSWORD_HASH_ITERATIONS,
    )

    return "$".join(
        [
            PASSWORD_HASH_ALGORITHM,
            str(PASSWORD_HASH_ITERATIONS),
            salt.hex(),
            password_hash.hex(),
        ]
    )


def verify_password(password: str, stored_hash: str) -> bool:
    """
    Verify a password against a previously generated password hash.
    """

    if not isinstance(password, str) or not isinstance(stored_hash, str):
        return False

    try:
        algorithm, iterations, salt_hex, hash_hex = stored_hash.split("$")

        if algorithm != PASSWORD_HASH_ALGORITHM:
            return False

        iterations = int(iterations)

        if iterations <= 0:
            return False

        salt = bytes.fromhex(salt_hex)
        expected_hash = bytes.fromhex(hash_hex)

        if not salt or not expected_hash:
            return False

        actual_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            iterations,
        )

        return hmac.compare_digest(actual_hash, expected_hash)

    except (ValueError, TypeError):
        return False
