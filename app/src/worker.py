import hashlib
import os
import time

import magic
import psycopg2
import yara
from prometheus_client import Counter, start_http_server

from analytics import export_scans_to_parquet
from models import get_pending_scans, update_scan_result

KNOWN_BAD_HASHES = {
    "d90ef1651fd9e7563e1a1450a16bd784e9a7e2d3df0f5a798dfc1bdf70a64aea",  # test.txt - seeded for demo
}

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_RULES_PATH = os.path.join(SCRIPT_DIR, "rules.yar")

POLL_INTERVAL = 5  # seconds

SCANS_PROCESSED = Counter("scans_processed_total", "Scans processed", ["verdict"])


def check_hash_blocklist(sha256):
    return sha256 in KNOWN_BAD_HASHES


def process_scan(scan_id, filename, filepath):
    print(f"Processing scan {scan_id}: {filename}")

    sha256 = compute_sha256(filepath)
    mime_mismatch, detected_mime = detect_mime_mismatch(filepath, filename)
    yara_matches = scan_with_yara(filepath)
    hash_flagged = check_hash_blocklist(sha256)

    reasons = []
    if hash_flagged:
        reasons.append("SHA256 matches known-bad hash")
    if mime_mismatch:
        reasons.append(f"MIME mismatch: detected {detected_mime}")
    if yara_matches:
        rule_names = [str(m) for m in yara_matches]
        reasons.append(f"YARA match: {', '.join(rule_names)}")

    status = "flagged" if reasons else "clean"
    verdict_reason = "; ".join(reasons) if reasons else None

    update_scan_result(scan_id, sha256, status, verdict_reason)
    print(f"Scan {scan_id} result: {status}")
    return status


def scan_with_yara(filepath, rules_path=DEFAULT_RULES_PATH):
    rules = yara.compile(filepath=rules_path)
    matches = rules.match(filepath)
    return matches


def detect_mime_mismatch(filepath, original_filename):
    """
    Returns (is_mismatch: bool, detected_type: str)
    Compares actual file content type against what the extension implies.
    """
    detected_mime = magic.from_file(filepath, mime=True)

    extension = original_filename.rsplit(".", 1)[-1].lower() if "." in original_filename else ""

    expected_mimes = {
        "pdf": "application/pdf",
        "txt": "text/plain",
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "png": "image/png",
        "exe": "application/x-dosexec",
    }

    expected = expected_mimes.get(extension)

    if expected is None:
        # unknown extension - can't compare, not necessarily suspicious
        return False, detected_mime

    is_mismatch = detected_mime != expected
    return is_mismatch, detected_mime


def compute_sha256(filepath):
    sha256 = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def process_pending():
    """Process every pending scan, then refresh the Parquet export."""
    processed = False
    for scan_id, filename, filepath in get_pending_scans():
        status = process_scan(scan_id, filename, filepath)
        SCANS_PROCESSED.labels(status).inc()
        processed = True

    if processed:
        try:
            count = export_scans_to_parquet()
            print(f"Exported {count} scans to Parquet")
        except Exception as e:
            print(f"Parquet export failed: {e}")


def main_loop():
    print("Worker started, polling every", POLL_INTERVAL, "seconds")
    while True:
        try:
            process_pending()
        except psycopg2.OperationalError as e:
            # Database unreachable: log it and try again on the next tick.
            print(f"Database unavailable, retrying in {POLL_INTERVAL}s: {e}")

        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    start_http_server(8000)
    main_loop()
