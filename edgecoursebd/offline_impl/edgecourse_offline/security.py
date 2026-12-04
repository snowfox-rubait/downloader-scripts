"""Secret handling helpers.

Guarantee: no intentional persistence, logging, or serialization of playback
secrets through these wrappers. Limitation: Python cannot reliably zeroize
memory; immutable strings, interpreter copies, and garbage collection may
retain bytes beyond best-effort clearing of bytearray-backed values.
"""
from __future__ import annotations

import re


class SecretError(TypeError):
    pass


class SecretBytes:
    __slots__ = ("_value", "_cleared")

    def __init__(self, value: bytes | bytearray):
        self._value = bytearray(value)
        self._cleared = False

    def __repr__(self) -> str:
        return f"SecretBytes(len={len(self._value)}, redacted=True)"

    __str__ = __repr__

    def __len__(self) -> int:
        return len(self._value)

    def __bool__(self) -> bool:
        return bool(self._value) and not self._cleared

    def __reduce__(self):
        raise SecretError("SecretBytes must not be serialized")

    def __getstate__(self):
        raise SecretError("SecretBytes must not be serialized")

    def _bytes(self) -> bytes:
        if self._cleared:
            raise SecretError("secret has been cleared")
        return bytes(self._value)

    def clear(self) -> None:
        for i in range(len(self._value)):
            self._value[i] = 0
        self._cleared = True


class SecretText:
    __slots__ = ("_value",)

    def __init__(self, value: str):
        self._value = SecretBytes(value.encode("utf-8"))

    def __repr__(self) -> str:
        return f"SecretText(len={len(self._value)}, redacted=True)"

    __str__ = __repr__

    def __len__(self) -> int:
        return len(self._value)

    def __bool__(self) -> bool:
        return bool(self._value)

    def __reduce__(self):
        raise SecretError("SecretText must not be serialized")

    def __getstate__(self):
        raise SecretError("SecretText must not be serialized")

    def _text(self) -> str:
        return self._value._bytes().decode("utf-8")

    def clear(self) -> None:
        self._value.clear()


_SECRET_PATTERNS = [
    re.compile(r"(?i)Bearer\s+[^\s,;]+"),
    re.compile(r"(?i)(x-auth-signature|x-auth-nonce|signature|authorization|cookie|token|secret|key)\s*[:=]\s*[^\s,;]+"),
    re.compile(r"content_id=[^&\s]+"),
]


def redact_text(text: str) -> str:
    out = text
    for pat in _SECRET_PATTERNS:
        out = pat.sub(lambda m: m.group(0).split("=")[0].split(":")[0] + "=<redacted>" if "=" in m.group(0) or ":" in m.group(0) else "<redacted>", out)
    return out


def assert_no_secrets(text: str, forbidden: list[str]) -> None:
    for value in forbidden:
        if value and value in text:
            raise AssertionError("secret leakage detected")
