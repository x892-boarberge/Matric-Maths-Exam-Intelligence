"""Local Windows Credential Manager for founder keys and reserved production storage.

No plaintext file, command-line secret, registry entry, browser storage or
third-party package. The Win32 API uses the current Windows user's vault.
Non-Windows systems keep the existing process-only hidden prompt.
"""
from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import getpass
import sys
import warnings

_TARGETS = {
    "development": "MethodMarker/Founder/FreeAI/Development",
    "research": "MethodMarker/Founder/FreeAI/Research",
}
_PRODUCTION_TARGET = "MethodMarker/Reserved/FreeAI/Production"
_SETUP_TARGETS = {**_TARGETS, "production": _PRODUCTION_TARGET}
_CRED_TYPE_GENERIC = 1
_CRED_PERSIST_LOCAL_MACHINE = 2
_ERROR_NOT_FOUND = 1168
_MAX_BLOB = 2560


class CredentialStoreError(RuntimeError):
    """Safe vault error (never includes a credential value)."""


class _Credential(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD), ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR), ("Comment", wintypes.LPWSTR),
        ("LastWritten", wintypes.FILETIME), ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
        ("Persist", wintypes.DWORD), ("AttributeCount", wintypes.DWORD),
        ("Attributes", ctypes.c_void_p), ("TargetAlias", wintypes.LPWSTR),
        ("UserName", wintypes.LPWSTR),
    ]


class _WindowsVault:
    def __init__(self):
        try:
            api = ctypes.WinDLL("Advapi32.dll", use_last_error=True)
        except (AttributeError, OSError):
            raise CredentialStoreError("Windows Credential Manager unavailable") from None
        ptr = ctypes.POINTER(_Credential)
        api.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(ptr)]
        api.CredReadW.restype = wintypes.BOOL
        api.CredWriteW.argtypes = [ptr, wintypes.DWORD]
        api.CredWriteW.restype = wintypes.BOOL
        api.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
        api.CredDeleteW.restype = wintypes.BOOL
        api.CredFree.argtypes = [ctypes.c_void_p]
        api.CredFree.restype = None
        self.api = api

    def read(self, target):
        p = ctypes.POINTER(_Credential)()
        if not self.api.CredReadW(target, _CRED_TYPE_GENERIC, 0, ctypes.byref(p)):
            if ctypes.get_last_error() == _ERROR_NOT_FOUND:
                return None
            raise CredentialStoreError("Credential Manager read failed")
        try:
            c = p.contents
            n = c.CredentialBlobSize
            if c.Type != _CRED_TYPE_GENERIC or not 0 < n <= _MAX_BLOB or not c.CredentialBlob:
                raise CredentialStoreError("Invalid saved credential")
            # UTF-16LE is also the format used by Windows' generic credential UI.
            try:
                value = ctypes.string_at(c.CredentialBlob, n).decode("utf-16-le").rstrip("\0")
            except UnicodeDecodeError:
                raise CredentialStoreError("Invalid saved credential encoding") from None
            if not value.strip() or "\0" in value:
                raise CredentialStoreError("Invalid saved credential")
            return value
        finally:
            self.api.CredFree(p)

    def write(self, target, value):
        blob = bytearray(value, "utf-16-le")
        if not 0 < len(blob) <= _MAX_BLOB or "\0" in value:
            raise CredentialStoreError("Invalid credential length or format")
        buffer = (ctypes.c_ubyte * len(blob)).from_buffer(blob)
        try:
            c = _Credential(Type=_CRED_TYPE_GENERIC, TargetName=target,
                            Comment="MethodMarker local FreeAI credential",
                            CredentialBlobSize=len(blob), CredentialBlob=ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte)),
                            Persist=_CRED_PERSIST_LOCAL_MACHINE, UserName="MethodMarker")
            if not self.api.CredWriteW(ctypes.byref(c), 0):
                raise CredentialStoreError("Credential Manager write failed")
        finally:
            ctypes.memset(ctypes.addressof(buffer), 0, len(blob))

    def delete(self, target):
        if not self.api.CredDeleteW(target, _CRED_TYPE_GENERIC, 0) and ctypes.get_last_error() != _ERROR_NOT_FOUND:
            raise CredentialStoreError("Credential Manager delete failed")


def hidden_token(prompt):
    """Refuse getpass's insecure echo fallback rather than display a key."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            value = getpass.getpass(prompt).strip()
    except (getpass.GetPassWarning, EOFError):
        raise CredentialStoreError("Use an interactive terminal with hidden input") from None
    if not value or "\0" in value:
        raise CredentialStoreError("API token required")
    return value


def freeai_token(role, *, no_save=False, replace=False):
    """Read the role's locally persisted key, or prompt once and save it.

    Read errors do not overwrite an existing credential; users can explicitly
    replace it. Save/read failures preserve process-only operation and warn.
    """
    target = _TARGETS[role]
    label = role.capitalize()
    vault = None
    if not no_save and sys.platform == "win32":
        try:
            vault = _WindowsVault()
            if not replace:
                existing = vault.read(target)
                if existing is not None:
                    print(f"FreeAI {label}: loaded from Windows Credential Manager.", flush=True)
                    return existing
        except CredentialStoreError:
            vault = None
            print(f"FreeAI {label}: vault unavailable; using a process-only token.", flush=True)
    if vault is not None:
        prompt = f"FreeAI {label} token (hidden; saved in your Windows Credential Manager): "
    else:
        prompt = f"FreeAI {label} token (hidden, this process only): "
    value = hidden_token(prompt)
    if vault is not None:
        try:
            vault.write(target, value)
            if vault.read(target) != value:
                raise CredentialStoreError("Credential Manager verification failed")
            print(f"FreeAI {label}: saved and verified in Windows Credential Manager.", flush=True)
        except CredentialStoreError:
            print(f"FreeAI {label}: could not verify saving; using a process-only token for this launch.", flush=True)
    return value



def reserved_production_token():
    """Explicit local founder rehearsal opt-in only; never provision production."""
    if sys.platform != "win32":
        raise CredentialStoreError("Production-key rehearsal requires the local Windows vault")
    key=_WindowsVault().read(_PRODUCTION_TARGET)
    if not key:
        raise CredentialStoreError("No reserved Production key; first run scripts/founder_credentials.py")
    print("FreeAI Production: loaded for explicit synthetic founder testing only.", flush=True)
    return key


def setup_credentials(*, replace=()):
    """Provision all three local entries without launching any provider.

    Production is held in a separate reserved target; freeai_token() only
    recognizes founder roles. A failed vault operation must not claim success.
    """
    if sys.platform != "win32":
        raise CredentialStoreError("Persistent key setup requires Windows Credential Manager")
    if not set(replace).issubset(_SETUP_TARGETS):
        raise CredentialStoreError("Unknown credential role")
    vault = _WindowsVault()
    for role, target in _SETUP_TARGETS.items():
        label = role.capitalize()
        if role not in replace and vault.read(target) is not None:
            print(f"FreeAI {label}: already saved; unchanged.", flush=True)
            continue
        value = hidden_token(f"FreeAI {label} token (hidden; saved in Windows Credential Manager): ")
        try:
            vault.write(target, value)
            if vault.read(target) != value:
                raise CredentialStoreError("Credential Manager verification failed")
            print(f"FreeAI {label}: saved and verified in Windows Credential Manager.", flush=True)
        finally:
            del value
    print("All three credentials are saved. Production is reserved; no API calls or deployment performed.", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Save all three MethodMarker FreeAI keys locally; do not launch the app.")
    parser.add_argument("--replace", action="append", choices=tuple(_SETUP_TARGETS), default=[],
                        help="Replace only this role; may be repeated. Other existing keys are retained.")
    args = parser.parse_args()
    try:
        setup_credentials(replace=args.replace)
    except CredentialStoreError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
