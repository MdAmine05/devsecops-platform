import os
import uuid
from flask import Flask, request, jsonify, Response, g
from werkzeug.utils import secure_filename
from models import create_scan, get_scan

import time

from prometheus_client import Counter,Histogram, generate_latest, CONTENT_TYPE_LATEST

import duckdb
from analytics import PARQUET_PATH

app = Flask(__name__)

UPLOAD_DIR = "/tmp/scandata"

REQUEST_COUNT = Counter(
    "http_requests_total", "Total HTTP requests", ["method", "endpoint", "status"]
)

REQUEST_LATENCY = Histogram(
    "http_request_duration_seconds", "Request latency in seconds", ["endpoint"]
)


@app.before_request
def start_timer():
    g.start = time.perf_counter()


@app.after_request
def count_request(response):
    endpoint = request.url_rule.rule if request.url_rule else "unmatched"
    REQUEST_COUNT.labels(request.method, endpoint, response.status_code).inc()
    if hasattr(g, "start"):
        REQUEST_LATENCY.labels(endpoint).observe(time.perf_counter() - g.start)
    return response



@app.route("/health", methods=["GET"])
def health_check():
    return "ok", 200

@app.route("/metrics", methods=["GET"])
def metrics():
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)

@app.route("/scans", methods=["POST"])
def create_scan_route():
    if "file" not in request.files:
        return jsonify({"error": "file is required"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "no file selected"}), 400

    original_name = secure_filename(file.filename)
    if not original_name:
        return jsonify({"error": "invalid filename"}), 400

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    safe_filename = f"{uuid.uuid4()}_{original_name}"
    filepath = os.path.join(UPLOAD_DIR, safe_filename)

    file.save(filepath)
    scan_id = create_scan(original_name, filepath)

    return jsonify({"id": scan_id}), 201


@app.route("/scans/<int:scan_id>", methods=["GET"])
def get_scan_route(scan_id):
    row = get_scan(scan_id)
    if row is None:
        return jsonify({"error": "scan not found"}), 404

    columns = ["id", "filename", "filepath", "sha256", "status", "verdict_reason", "created_at", "updated_at"]
    result = dict(zip(columns, row))
    return jsonify(result), 200

@app.route("/data/summary", methods=["GET"])
def data_summary():
    if not os.path.exists(PARQUET_PATH):
        return jsonify({"total": 0, "by_status": {}, "top_reasons": []}), 200

    con = duckdb.connect()
    by_status = con.execute(
        f"SELECT status, COUNT(*) FROM read_parquet('{PARQUET_PATH}') GROUP BY status"
    ).fetchall()
    top_reasons = con.execute(
        f"SELECT verdict_reason, COUNT(*) AS n FROM read_parquet('{PARQUET_PATH}') "
        "WHERE verdict_reason IS NOT NULL GROUP BY verdict_reason ORDER BY n DESC LIMIT 5"
    ).fetchall()
    con.close()

    return jsonify({
        "total": sum(n for _, n in by_status),
        "by_status": {status: n for status, n in by_status},
        "top_reasons": [{"reason": r, "count": n} for r, n in top_reasons],
    }), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
