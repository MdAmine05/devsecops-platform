import hashlib

from worker import (
    check_hash_blocklist,
    compute_sha256,
    detect_mime_mismatch,
    scan_with_yara,
)

# sha256 of the bytes b"test file content\n", the value sha256sum printed earlier
KNOWN_HASH = "d90ef1651fd9e7563e1a1450a16bd784e9a7e2d3df0f5a798dfc1bdf70a64aea"


def test_sha256_matches_known_value(tmp_path):
    f = tmp_path / "sample.txt"
    f.write_bytes(b"test file content\n")
    assert compute_sha256(str(f)) == KNOWN_HASH


def test_sha256_chunked_read_matches_one_shot(tmp_path):
    data = b"A" * 100_000  # far bigger than the 8192-byte chunk size
    f = tmp_path / "big.bin"
    f.write_bytes(data)
    assert compute_sha256(str(f)) == hashlib.sha256(data).hexdigest()


def test_blocklist_flags_known_hash():
    assert check_hash_blocklist(KNOWN_HASH) is True


def test_blocklist_ignores_unknown_hash():
    assert check_hash_blocklist("0" * 64) is False


def test_mime_mismatch_detected(tmp_path):
    f = tmp_path / "invoice.pdf"
    f.write_text("just plain text, not a pdf")
    mismatch, detected = detect_mime_mismatch(str(f), "invoice.pdf")
    assert mismatch is True
    assert detected == "text/plain"


def test_mime_match_is_not_flagged(tmp_path):
    f = tmp_path / "notes.txt"
    f.write_text("just plain text")
    mismatch, _ = detect_mime_mismatch(str(f), "notes.txt")
    assert mismatch is False


def test_yara_flags_suspicious_content(tmp_path):
    f = tmp_path / "x.txt"
    f.write_text("some code: eval(userInput)")
    assert [m.rule for m in scan_with_yara(str(f))] == ["Suspicious_Strings"]


def test_yara_ignores_clean_content(tmp_path):
    f = tmp_path / "y.txt"
    f.write_text("hello world")
    assert scan_with_yara(str(f)) == []
