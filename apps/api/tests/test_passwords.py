from argon2 import extract_parameters
from argon2.low_level import Type

from app.core.passwords import hash_password, verify_password


def test_argon2id_salts_parameters_and_verification():
    password = "Synthetic passphrase 123!"
    first, second = hash_password(password), hash_password(password)
    assert first != second
    parameters = extract_parameters(first)
    assert parameters.type == Type.ID
    assert (parameters.memory_cost, parameters.time_cost, parameters.parallelism) == (65536, 3, 4)
    assert verify_password(password, first)
    assert not verify_password("wrong synthetic password", first)
    assert not verify_password(password, "malformed-hash")


def test_password_spaces_and_unicode_preserved():
    password = "  Synthetic unicode passphrase \u00e9  "
    encoded = hash_password(password)
    assert verify_password(password, encoded)
    assert not verify_password(password.strip(), encoded)
