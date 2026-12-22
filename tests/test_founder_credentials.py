"""Test credential lifecycle with synthetic values only; real vault on Windows."""
import getpass
import sys
import uuid
import warnings

import pytest

from scripts import founder_credentials as credentials


class FakeVault:
    def __init__(self):
        self.values = {}
        self.writes = []
        self.reads = []

    def read(self, target):
        self.reads.append(target)
        return self.values.get(target)

    def write(self, target, value):
        self.writes.append(target)
        self.values[target] = value


@pytest.fixture
def simulated_windows(monkeypatch):
    vault = FakeVault()
    monkeypatch.setattr(credentials, "_WindowsVault", lambda: vault)
    monkeypatch.setattr(credentials.sys, "platform", "win32")
    return vault


def test_first_launch_saves_separate_roles_and_relaunch_has_no_prompt(
    simulated_windows, monkeypatch, capsys
):
    keys = iter(["synthetic-development-only", "synthetic-research-only"])
    monkeypatch.setattr(credentials, "hidden_token", lambda prompt: next(keys))
    assert credentials.freeai_token("development") == "synthetic-development-only"
    assert credentials.freeai_token("research") == "synthetic-research-only"
    assert set(simulated_windows.values) == set(credentials._TARGETS.values())
    # A third prompt would raise StopIteration, so this verifies reuse.
    assert credentials.freeai_token("development") == "synthetic-development-only"
    assert credentials.freeai_token("research") == "synthetic-research-only"
    assert len(simulated_windows.writes) == 2
    output = capsys.readouterr().out
    assert "saved and verified" in output and "loaded from" in output
    assert "synthetic-development-only" not in output
    assert "synthetic-research-only" not in output


def test_replacement_does_not_overwrite_other_role(simulated_windows, monkeypatch):
    d, r = credentials._TARGETS["development"], credentials._TARGETS["research"]
    simulated_windows.values.update({d: "old-synthetic", r: "separate-synthetic"})
    monkeypatch.setattr(credentials, "hidden_token", lambda prompt: "replacement-synthetic")
    assert credentials.freeai_token("development", replace=True) == "replacement-synthetic"
    assert simulated_windows.values == {d: "replacement-synthetic", r: "separate-synthetic"}


def test_process_only_bypasses_saved_credentials(simulated_windows, monkeypatch):
    simulated_windows.values[credentials._TARGETS["development"]] = "old-synthetic"
    monkeypatch.setattr(credentials, "hidden_token", lambda prompt: "process-only-synthetic")
    assert credentials.freeai_token("development", no_save=True) == "process-only-synthetic"
    assert not simulated_windows.reads and not simulated_windows.writes


def test_vault_read_failure_does_not_overwrite(simulated_windows, monkeypatch, capsys):
    def fail(*args):
        raise credentials.CredentialStoreError("synthetic-error")
    monkeypatch.setattr(simulated_windows, "read", fail)
    monkeypatch.setattr(credentials, "hidden_token", lambda prompt: "process-only-synthetic")
    assert credentials.freeai_token("research") == "process-only-synthetic"
    assert not simulated_windows.writes
    assert "vault unavailable" in capsys.readouterr().out


def test_vault_write_failure_is_reported_without_secret(simulated_windows, monkeypatch, capsys):
    def fail(*args):
        raise credentials.CredentialStoreError("synthetic-error")
    monkeypatch.setattr(simulated_windows, "write", fail)
    monkeypatch.setattr(credentials, "hidden_token", lambda prompt: "do-not-print-synthetic")
    assert credentials.freeai_token("development") == "do-not-print-synthetic"
    output = capsys.readouterr().out
    assert "could not verify saving" in output and "do-not-print-synthetic" not in output


def test_non_windows_never_attempts_vault(monkeypatch):
    monkeypatch.setattr(credentials.sys, "platform", "linux")
    monkeypatch.setattr(credentials, "_WindowsVault", lambda: pytest.fail("must not access Windows vault"))
    monkeypatch.setattr(credentials, "hidden_token", lambda prompt: "process-only-synthetic")
    assert credentials.freeai_token("development") == "process-only-synthetic"


def test_hidden_prompt_never_falls_back_to_echo(monkeypatch):
    def unsafe(*args):
        warnings.warn("unsafe", getpass.GetPassWarning)
        pytest.fail("echo would follow")
    monkeypatch.setattr(credentials.getpass, "getpass", unsafe)
    with pytest.raises(credentials.CredentialStoreError, match="hidden input"):
        credentials.hidden_token("hidden")


@pytest.mark.skipif(sys.platform != "win32", reason="actual Windows Credential Manager required")
def test_real_windows_vault_round_trip_and_cleanup():
    # Unique test target: never read, overwrite or delete a founder key.
    target = "MethodMarker/Test/" + str(uuid.uuid4())
    vault = credentials._WindowsVault()
    try:
        assert vault.read(target) is None
        vault.write(target, "synthetic-windows-only-é")
        assert credentials._WindowsVault().read(target) == "synthetic-windows-only-é"
        vault.write(target, "synthetic-replacement")
        assert credentials._WindowsVault().read(target) == "synthetic-replacement"
    finally:
        vault.delete(target)
    assert vault.read(target) is None


@pytest.mark.parametrize("enabled", [True, False])
def test_launcher_only_retrieves_credentials_when_llm_requested(monkeypatch, tmp_path, enabled):
    import os
    from types import SimpleNamespace
    from unittest.mock import patch
    from scripts import run_founder_preview as launcher
    from tutor import schema_migrations, v7_application

    received = []
    def retrieve(role, **kwargs):
        received.append((role, kwargs))
        return "synthetic-" + role
    monkeypatch.setattr(launcher, "freeai_token", retrieve)
    monkeypatch.setattr(launcher, "ROOT", tmp_path)
    monkeypatch.setattr(schema_migrations, "create_fresh_database", lambda db: None)
    def server(**kwargs):
        assert kwargs["synthetic_llm"] is enabled
        if enabled:
            assert os.environ["MATRICMATH_LLM_FREE_KEY"] == "synthetic-development"
            assert os.environ["MATRICMATH_LLM_RESEARCH_KEY"] == "synthetic-research"
        else:
            assert os.environ["MATRICMATH_LLM_OFF"] == "1"
            assert not any(k.startswith("MATRICMATH_LLM_") and k.endswith("_KEY") for k in os.environ)
        return SimpleNamespace(server_port=8779, serve_forever=lambda: None,
                               server_close=lambda: None, tutor_store=SimpleNamespace(close=lambda: None))
    monkeypatch.setattr(v7_application, "create_v7_server", server)
    argv = ["run_founder_preview.py", "--v7", "--no-browser"]
    if enabled:
        argv += ["--llm", "--research-llm", "--replace-keys"]
    monkeypatch.setattr(sys, "argv", argv)
    with patch.dict(os.environ):
        os.environ.pop("MATRICMATH_LLM_OFF", None)
        launcher.main()
    assert received == ([("development", {"no_save": False, "replace": True}),
                         ("research", {"no_save": False, "replace": True})] if enabled else [])


def test_three_key_setup_saves_reserved_production_without_runtime_access(
    simulated_windows, monkeypatch, capsys
):
    keys = iter(["synthetic-dev", "synthetic-res", "synthetic-prod"])
    monkeypatch.setattr(credentials, "hidden_token", lambda prompt: next(keys))
    credentials.setup_credentials()
    assert simulated_windows.values == {
        credentials._TARGETS["development"]: "synthetic-dev",
        credentials._TARGETS["research"]: "synthetic-res",
        credentials._PRODUCTION_TARGET: "synthetic-prod",
    }
    # All existing entries skip the hidden prompt on rerun.
    credentials.setup_credentials()
    assert len(simulated_windows.writes) == 3
    with pytest.raises(KeyError):
        credentials.freeai_token("production")
    assert len(simulated_windows.writes) == 3
    out = capsys.readouterr().out
    assert "All three credentials are saved" in out
    assert "synthetic-prod" not in out


def test_setup_can_replace_production_only(simulated_windows, monkeypatch):
    for role, target in credentials._SETUP_TARGETS.items():
        simulated_windows.values[target] = "synthetic-" + role
    monkeypatch.setattr(credentials, "hidden_token", lambda prompt: "synthetic-replacement")
    credentials.setup_credentials(replace=["production"])
    assert simulated_windows.writes == [credentials._PRODUCTION_TARGET]
    assert simulated_windows.values[credentials._PRODUCTION_TARGET] == "synthetic-replacement"
    assert simulated_windows.values[credentials._TARGETS["development"]] == "synthetic-development"
    assert simulated_windows.values[credentials._TARGETS["research"]] == "synthetic-research"


def test_setup_fails_explicitly_when_persistence_unavailable(simulated_windows, monkeypatch, capsys):
    def fail(*args):
        raise credentials.CredentialStoreError("vault unavailable")
    monkeypatch.setattr(simulated_windows, "write", fail)
    monkeypatch.setattr(credentials, "hidden_token", lambda prompt: "synthetic-only")
    with pytest.raises(credentials.CredentialStoreError):
        credentials.setup_credentials()
    assert "All three credentials are saved" not in capsys.readouterr().out


def test_explicit_production_rehearsal_reads_reserved_only(simulated_windows,monkeypatch,capsys):
    simulated_windows.values[credentials._PRODUCTION_TARGET]="synthetic-prod"
    assert credentials.reserved_production_token()=="synthetic-prod"
    assert simulated_windows.reads==[credentials._PRODUCTION_TARGET]
    assert "synthetic-prod" not in capsys.readouterr().out


def test_production_rehearsal_requires_existing_key(simulated_windows):
    with pytest.raises(credentials.CredentialStoreError,match="No reserved Production key"):
        credentials.reserved_production_token()
