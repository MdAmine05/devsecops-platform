import os
import uuid
from flask import Flask, request, jsonify
from werkzeug.utils import secure_filename
from models import create_scan, get_scan

app = Flask(__name__)

UPLOAD_DIR = "/tmp/scandata"


@app.route("/health", methods=["GET"])
def health_check():
    return "ok", 200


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


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
