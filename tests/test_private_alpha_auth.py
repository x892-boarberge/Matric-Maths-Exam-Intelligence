"""Unit checks for the standalone alpha credential registry."""
import base64
import hashlib
import json
import importlib.util
from pathlib import Path
import sys
import pytest

spec = importlib.util.spec_from_file_location("private_alpha_auth", Path(__file__).resolve().parents[1] / "scripts" / "private_alpha_auth.py")
auth = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = auth
spec.loader.exec_module(auth)


def digest(password):
    return hashlib.sha256(password.encode()).digest()


def header(name, password):
    return "Basic " + base64.b64encode(f"{name}:{password}".encode()).decode()


def test_roles_and_invalid_credentials():
    registry = auth.CredentialRegistry.from_config(digest("f"*40), json.dumps({"tester-01": digest("t"*40).hex()}))
    assert registry.authenticate(header("founder", "f"*40)).is_founder
    assert registry.authenticate(header("tester-01", "t"*40)) == auth.Principal("tester-01", False)
    for value in ("", "Basic !!!", header("founder", "t"*40), header("tester-02", "t"*40), header("tester-01", "wrong")):
        assert registry.authenticate(value) is None


def test_cap_and_unique_credentials():
    entries = {f"tester-{i:02d}": digest(str(i)*40).hex() for i in range(1, 16)}
    registry = auth.CredentialRegistry.from_config(digest("f"*40), json.dumps(entries))
    assert len(registry.digests) == 16
    entries["tester-16"] = digest("z"*40).hex()
    with pytest.raises(ValueError):
        auth.CredentialRegistry.from_config(digest("f"*40), json.dumps(entries))
    with pytest.raises(ValueError):
        auth.CredentialRegistry.from_config(digest("f"*40), json.dumps({"tester-01": digest("f"*40).hex()}))


@pytest.mark.parametrize("config", ["[]", "null", "{", '{"tester-01":"bad"}', '{"tester-01":"x","tester-01":"y"}', '{"founder":"bad"}'])
def test_invalid_configuration(config):
    with pytest.raises(ValueError):
        auth.CredentialRegistry.from_config(digest("f"*40), config)


def test_empty_registry_and_immutable_mapping():
    registry = auth.CredentialRegistry.from_config(digest("f"*40), "{}")
    assert registry.authenticate(header("tester-01", "t"*40)) is None
    with pytest.raises(TypeError):
        registry.digests["tester-01"] = digest("t"*40)


def test_admission_limit_is_configurable():
    entries = {f"tester-{i:02d}": digest(str(i)*40).hex() for i in range(1, 21)}
    with pytest.raises(ValueError):
        auth.CredentialRegistry.from_config(digest("f"*40), json.dumps(entries))
    registry = auth.CredentialRegistry.from_config(digest("f"*40), json.dumps(entries), max_testers=20)
    assert len(registry.digests) == 21
    assert registry.authenticate(header("tester-20", "20"*40)) == auth.Principal("tester-20", False)


@pytest.mark.parametrize("limit", [-1, True, 1001, "15"])
def test_invalid_admission_limits(limit):
    with pytest.raises(ValueError):
        auth.CredentialRegistry.from_config(digest("f"*40), "{}", max_testers=limit)
