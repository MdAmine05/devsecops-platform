import os
import duckdb
from models import get_finished_scans

# Lives on the shared volume so the worker can write it and the API can read it
ANALYTICS_DIR = os.getenv("ANALYTICS_DIR", "/tmp/scandata/analytics")
PARQUET_PATH = os.path.join(ANALYTICS_DIR, "scans.parquet")


def export_scans_to_parquet():
    rows = get_finished_scans()
    os.makedirs(ANALYTICS_DIR, exist_ok=True)

    tmp_path = PARQUET_PATH + ".tmp"
    con = duckdb.connect()
    con.execute(
        "CREATE TABLE scans (id INTEGER, filename VARCHAR, sha256 VARCHAR, "
        "status VARCHAR, verdict_reason VARCHAR, created_at TIMESTAMP, updated_at TIMESTAMP)"
    )
    if rows:
        con.executemany("INSERT INTO scans VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
    con.execute(f"COPY scans TO '{tmp_path}' (FORMAT PARQUET)")
    con.close()

    os.replace(tmp_path, PARQUET_PATH)  # atomic swap
    return len(rows)
