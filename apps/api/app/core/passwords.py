"""Argon2id only; never log arguments or encoded hashes."""

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.profiles import RFC_9106_LOW_MEMORY

_hasher = PasswordHasher.from_parameters(RFC_9106_LOW_MEMORY)


def hash_password(password: str) -> str:
    """Hash an already validated password with a fresh cryptographic salt."""
    return _hasher.hash(password)


def verify_password(password: str, encoded_hash: str) -> bool:
    """Return False for mismatches and malformed hashes, without exposing details."""
    try:
        return _hasher.verify(encoded_hash, password)
    except (VerificationError, InvalidHashError):
        return False
