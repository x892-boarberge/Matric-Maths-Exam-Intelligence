import json
from scripts.check_llm_secrets import scan

def test_exact_redaction_no_secret_in_report(tmp_path):
    old=b"synthetic-exposed-token-12345678"
    p=tmp_path/"note.txt"
    p.write_bytes(b"key="+old+b"\n")
    result=scan(tmp_path,exact=old,redact=True)
    assert result["findings"][0]["exact_matches"]==1
    assert old.decode() not in json.dumps(result)
    assert old not in p.read_bytes()
    assert p.read_text()=="key=[REDACTED_EXPOSED_TOKEN]\n"
    assert not list(tmp_path.glob(".redacted-*"))

def test_no_binary_or_history_rewrite(tmp_path):
    old=b"synthetic-exposed-token-12345678"
    (tmp_path/".git").mkdir()
    (tmp_path/".git"/"history").write_bytes(old)
    p=tmp_path/"archive.bin";p.write_bytes(b"\0"+old)
    result=scan(tmp_path,exact=old,redact=True)
    assert result["findings"]==[]
    assert old in p.read_bytes() and old in (tmp_path/".git"/"history").read_bytes()
