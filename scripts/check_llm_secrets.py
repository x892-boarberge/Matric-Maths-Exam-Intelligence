"""Local current-tree credential scan. Reports paths/counts, never values.

Optional exact redaction requires the OLD token at a hidden prompt. Git
history, chats, remote backups, binary archives and other copies are outside
its scope. Revoke a potentially exposed token even if no match is found.
"""
import argparse
import getpass
from pathlib import Path
import re
import os
import tempfile

PATTERNS={
    "known_token_prefix":re.compile(rb"(?i)(?:sk-(?:proj-|live-|test-)?[A-Za-z0-9_-]{24,}|freeai[_-][A-Za-z0-9_-]{25,}|ghp_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{40,})"),
    "quoted_key_assignment":re.compile(rb"""(?i)(?:api[_-]?key|MATRICMATH_LLM_(?:FREE_|PREMIUM_|RESEARCH_)?KEY|FREEAI_API_KEY)\s*[:=]\s*["'][A-Za-z0-9_./+-]{24,}["']"""),
    "bearer_literal":re.compile(rb"(?i)Bearer\s+[A-Za-z0-9_-]{30,}"),
}
SKIP={".git","__pycache__",".pytest_cache",".venv","node_modules"}


def scan(root,*,exact=None,redact=False):
    if redact and (not exact or len(exact)<16):
        raise ValueError("exact token of at least 16 characters required")
    found=[]
    scanned=0
    skipped=0
    for p in Path(root).rglob("*"):
        if not p.is_file() or p.is_symlink() or any(x in SKIP for x in p.relative_to(root).parts):
            continue
        try:
            if p.stat().st_size>30*1024*1024:
                skipped+=1;continue
            raw=p.read_bytes()
            if b"\0" in raw:
                skipped+=1;continue
            raw.decode("utf-8")
        except (OSError,UnicodeError):
            skipped+=1;continue
        scanned+=1
        counts={name:len(rx.findall(raw)) for name,rx in PATTERNS.items() if rx.search(raw)}
        n=raw.count(exact) if exact else 0
        if n or counts:
            rel=str(p.relative_to(root))
            if exact:rel=rel.replace(exact.decode("utf-8"),"[REDACTED]")
            found.append({"path":rel,"patterns":counts,"exact_matches":n})
        if n and redact:
            replacement=raw.replace(exact,b"[REDACTED_EXPOSED_TOKEN]")
            # No backup containing the old token. Replace the original
            # atomically after writing only the redacted bytes.
            fd,tmp=tempfile.mkstemp(dir=p.parent,prefix=".redacted-")
            try:
                with os.fdopen(fd,"wb") as f:f.write(replacement)
                os.chmod(tmp,p.stat().st_mode)
                os.replace(tmp,p)
            finally:
                if os.path.exists(tmp):os.unlink(tmp)
    return {"scanned":scanned,"skipped_nontext_or_large":skipped,"findings":found}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path("."))
    p.add_argument("--exact",action="store_true",help="Prompt for old token without echo.")
    p.add_argument("--redact",action="store_true",help="Replace exact matches only in current text files.")
    a=p.parse_args()
    if a.redact and not a.exact:p.error("--redact requires --exact")
    exact=getpass.getpass("Old exposed token (hidden): ").encode() if a.exact else None
    if a.exact and len(exact)<16:p.error("token too short")
    report=scan(a.root.resolve(),exact=exact,redact=a.redact)
    print("Scanned text files:",report["scanned"],"Skipped binary/large:",report["skipped_nontext_or_large"])
    for finding in report["findings"]:print(finding)
    print("Review changed files with git diff --stat. Rotate token; current-tree redaction does not remove history or chats.")

if __name__=="__main__":main()
