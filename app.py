from flask import Flask, jsonify, request, send_from_directory
import json
import os
import uuid
from datetime import datetime
from threading import Lock

app = Flask(__name__)

QUEUE_FILE = "queue.json"
lock = Lock()


def now_iso():
    return datetime.utcnow().isoformat() + "Z"


def load_queue():
    """Load queue from JSON file."""
    if not os.path.exists(QUEUE_FILE):
        return []
    with open(QUEUE_FILE, "r") as f:
        data = json.load(f)
        return data.get("queue", [])


def save_queue(queue):
    """Save queue to JSON file."""
    with open(QUEUE_FILE, "w") as f:
        json.dump({"queue": queue}, f, indent=2)


def sort_queue(queue):
    """Sort by priority (desc) then created_at (oldest first)."""
    return sorted(queue, key=lambda item: (-item.get("priority", 0), item.get("created_at", "")))


@app.route("/")
def index():
    # Serve the static HTML file
    return send_from_directory("static", "index.html")


@app.route("/api/queue", methods=["GET"])
def get_queue():
    with lock:
        queue = load_queue()
        queue = sort_queue(queue)
    return jsonify(queue)


@app.route("/api/queue", methods=["POST"])
def add_to_queue():
    data = request.get_json(force=True)

    required_fields = ["name", "species", "priority", "issue"]
    missing = [f for f in required_fields if f not in data]
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

    with lock:
        queue = load_queue()
        item_id = str(uuid.uuid4())
        timestamp = now_iso()
        new_item = {
            "id": item_id,
            "name": data["name"],
            "species": data["species"],
            "priority": int(data["priority"]),
            "issue": data["issue"],
            "status": data.get("status", "waiting"),
            "created_at": timestamp,
            "updated_at": timestamp,
        }
        queue.append(new_item)
        save_queue(queue)

    return jsonify(new_item), 201


@app.route("/api/queue/<item_id>", methods=["PUT"])
def update_queue_item(item_id):
    data = request.get_json(force=True)

    with lock:
        queue = load_queue()
        for item in queue:
            if item["id"] == item_id:
                # Update allowed fields
                for field in ["name", "species", "priority", "issue", "status"]:
                    if field in data:
                        if field == "priority":
                            item[field] = int(data[field])
                        else:
                            item[field] = data[field]
                item["updated_at"] = now_iso()
                save_queue(queue)
                return jsonify(item)

    return jsonify({"error": "Item not found"}), 404


@app.route("/api/queue/<item_id>", methods=["DELETE"])
def delete_queue_item(item_id):
    with lock:
        queue = load_queue()
        new_queue = [item for item in queue if item["id"] != item_id]
        if len(new_queue) == len(queue):
            return jsonify({"error": "Item not found"}), 404
        save_queue(new_queue)
    return jsonify({"success": True}), 200


if __name__ == "__main__":
    # Make sure the static folder exists
    os.makedirs("static", exist_ok=True)
    app.run(debug=True)
