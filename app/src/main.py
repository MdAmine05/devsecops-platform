from flask import Flask, request, jsonify
from models import create_scan, get_scan

app = Flask(__name__)


@app.route("/health", methods=["GET"])
def health_check():
    return "ok", 200


@app.route("/scans", methods=["POST"])
def create_scan_route():
    data = request.get_json(silent=True) or {}
    filename = data.get("filename")

    if not filename:
        return jsonify({"error": "filename is required"}), 400

    filepath = f"/data/{filename}"
    new_id = create_scan(filename, filepath)
    return jsonify({"id": new_id}), 201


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
