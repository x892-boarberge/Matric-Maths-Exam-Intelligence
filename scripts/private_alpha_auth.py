"""Private-alpha credential registry. Not wired into the hosted gateway yet."""
from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass
import hashlib
import json
import re
import secrets
from types import MappingProxyType
from typing import Mapping

DEFAULT_MAX_TESTERS = 15
MAX_STATIC_TESTERS = 1000  # Configuration registry only; not a public identity store.
_NAME = re.compile(r"tester-[0-9]{2,12}")
_DIGEST = re.compile(r"[0-9a-f]{64}")
_PASSWORD = re.compile(rb"[A-Za-z0-9_-]{32,128}")


@dataclass(frozen=True)
class Principal:
    username: str
    is_founder: bool


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate credential entry")
        result[key] = value
    return result


@dataclass(frozen=True)
class CredentialRegistry:
    digests: Mapping[str, bytes]

    @classmethod
    def from_config(cls, founder_digest: bytes, tester_json: str, *, max_testers: int = DEFAULT_MAX_TESTERS):
        if type(max_testers) is not int or not 0 <= max_testers <= MAX_STATIC_TESTERS:
            raise ValueError("Invalid admission limit")
        if not isinstance(founder_digest, bytes) or len(founder_digest) != 32:
            raise ValueError("Invalid founder digest")
        if len(tester_json) > 100000:
            raise ValueError("Credential configuration too large")
        try:
            entries = json.loads(tester_json, object_pairs_hook=_unique_object)
        except (ValueError, TypeError):
            raise ValueError("Invalid tester credential configuration") from None
        if not isinstance(entries, dict) or len(entries) > max_testers:
            raise ValueError("Invalid tester count")
        digests = {"founder": founder_digest}
        for name, digest in entries.items():
            if not _NAME.fullmatch(name) or int(name[7:]) == 0 or not isinstance(digest, str) or not _DIGEST.fullmatch(digest):
                raise ValueError("Invalid tester credential entry")
            raw = bytes.fromhex(digest)
            if raw in digests.values():
                raise ValueError("Credentials must be unique")
            digests[name] = raw
        return cls(MappingProxyType(digests))

    def authenticate(self, header: str) -> Principal | None:
        if len(header) > 512 or not header.startswith("Basic "):
            return None
        try:
            username, password = base64.b64decode(header[6:], validate=True).split(b":", 1)
            name = username.decode("ascii")
        except (ValueError, binascii.Error, UnicodeError):
            return None
        if not _PASSWORD.fullmatch(password):
            return None
        expected = self.digests.get(name)
        matched = secrets.compare_digest(hashlib.sha256(password).digest(),
                                         expected if expected is not None else bytes(32))
        if not matched or expected is None:
            return None
        return Principal(name, name == "founder")
