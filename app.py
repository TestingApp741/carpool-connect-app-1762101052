from flask import Flask, jsonify, request, abort
from flask_cors import CORS
from datetime import datetime
import uuid

app = Flask(__name__)
CORS(app)

# In-memory stores for demonstration purposes
users = {}
rides = {}
messages = {}
payments = {}
admin_logs = []

# Utility functions
def generate_id():
    return str(uuid.uuid4())

def validate_user_data(data):
    required_fields = {"email", "password", "name"}
    if not all(field in data for field in required_fields):
        abort(400, description="Missing required user fields")
    # Basic email format check
    if "@" not in data["email"]:
        abort(400, description="Invalid email format")

def validate_ride_data(data):
    required_fields = {"driver_id", "origin", "destination", "departure_time", "seats_available"}
    if not all(field in data for field in required_fields):
        abort(400, description="Missing required ride fields")
    try:
        datetime.fromisoformat(data["departure_time"])
    except ValueError:
        abort(400, description="Invalid departure_time format, must be ISO8601")
    if not isinstance(data["seats_available"], int) or data["seats_available"] < 1:
        abort(400, description="seats_available must be a positive integer")

def log_admin_action(action, details):
    admin_logs.append({
        "timestamp": datetime.utcnow().isoformat(),
        "action": action,
        "details": details
    })

# Routes

@app.route("/")
def index():
    return jsonify({
        "message": "Welcome to the Carpool Mobile Application API",
        "version": "1.0",
        "status": "running"
    })

# User Authentication APIs

@app.route("/api/users/register", methods=["POST"])
def register_user():
    data = request.json
    validate_user_data(data)
    if any(u["email"] == data["email"] for u in users.values()):
        abort(409, description="Email already registered")
    user_id = generate_id()
    users[user_id] = {
        "id": user_id,
        "email": data["email"],
        "password": data["password"],  # NOTE: In production, passwords must be hashed!
        "name": data["name"],
        "phone": data.get("phone"),
        "social_ids": data.get("social_ids", {}),
        "created_at": datetime.utcnow().isoformat(),
        "profile": {}
    }
    return jsonify({"user_id": user_id}), 201

@app.route("/api/users/login", methods=["POST"])
def login_user():
    data = request.json
    email = data.get("email")
    password = data.get("password")
    if not email or not password:
        abort(400, description="Email and password required")
    user = next((u for u in users.values() if u["email"] == email and u["password"] == password), None)
    if not user:
        abort(401, description="Invalid credentials")
    # Generate a simple token (for demo only)
    token = generate_id()
    user["token"] = token
    return jsonify({"token": token, "user_id": user["id"]})

@app.route("/api/users/<user_id>/profile", methods=["GET", "PUT"])
def user_profile(user_id):
    user = users.get(user_id)
    if not user:
        abort(404, description="User not found")
    if request.method == "GET":
        profile = user.get("profile", {})
        return jsonify({"user_id": user_id, "profile": profile})
    elif request.method == "PUT":
        data = request.json
        user["profile"].update(data)
        return jsonify({"message": "Profile updated", "profile": user["profile"]})

# Ride Management APIs

@app.route("/api/rides", methods=["POST"])
def create_ride():
    data = request.json
    validate_ride_data(data)
    driver_id = data["driver_id"]
    if driver_id not in users:
        abort(404, description="Driver user not found")
    ride_id = generate_id()
    rides[ride_id] = {
        "id": ride_id,
        "driver_id": driver_id,
        "origin": data["origin"],
        "destination": data["destination"],
        "departure_time": data["departure_time"],
        "seats_available": data["seats_available"],
        "passengers": [],
        "created_at": datetime.utcnow().isoformat(),
        "status": "scheduled"
    }
    return jsonify({"ride_id": ride_id}), 201

@app.route("/api/rides/search", methods=["GET"])
def search_rides():
    origin = request.args.get("origin")
    destination = request.args.get("destination")
    departure_after = request.args.get("departure_after")
    departure_before = request.args.get("departure_before")
    filtered_rides = []
    for ride in rides.values():
        if origin and origin.lower() not in ride["origin"].lower():
            continue
        if destination and destination.lower() not in ride["destination"].lower():
            continue
        dep_time = datetime.fromisoformat(ride["departure_time"])
        if departure_after:
            try:
                after_dt = datetime.fromisoformat(departure_after)
                if dep_time < after_dt:
                    continue
            except ValueError:
                abort(400, description="Invalid departure_after format")
        if departure_before:
            try:
                before_dt = datetime.fromisoformat(departure_before)
                if dep_time > before_dt:
                    continue
            except ValueError:
                abort(400, description="Invalid departure_before format")
        if ride["status"] != "scheduled":
            continue
        filtered_rides.append(ride)
    return jsonify({"rides": filtered_rides})

@app.route("/api/rides/<ride_id>/join", methods=["POST"])
def join_ride(ride_id):
    ride = rides.get(ride_id)
    if not ride:
        abort(404, description="Ride not found")
    if ride["status"] != "scheduled":
        abort(400, description="Cannot join ride that is not scheduled")
    data = request.json
    passenger_id = data.get("passenger_id")
    if not passenger_id or passenger_id not in users:
        abort(400, description="Valid passenger_id required")
    if passenger_id in ride["passengers"]:
        abort(400, description="Passenger already joined this ride")
    if ride["seats_available"] < 1:
        abort(400, description="No seats available")
    ride["passengers"].append(passenger_id)
    ride["seats_available"] -= 1
    return jsonify({"message": "Joined ride successfully", "ride_id": ride_id})

@app.route("/api/rides/<ride_id>/status", methods=["PUT"])
def update_ride_status(ride_id):
    ride = rides.get(ride_id)
    if not ride:
        abort(404, description="Ride not found")
    data = request.json
    status = data.get("status")
    if status not in {"scheduled", "ongoing", "completed", "cancelled"}:
        abort(400, description="Invalid status value")
    ride["status"] = status
    return jsonify({"message": f"Ride status updated to {status}", "ride_id": ride_id})

# Real-time Updates (simplified polling endpoint)

@app.route("/api/rides/<ride_id>/updates", methods=["GET"])
def ride_updates(ride_id):
    ride = rides.get(ride_id)
    if not ride:
        abort(404, description="Ride not found")
    # For demo, return current ride status and passengers
    return jsonify({
        "ride_id": ride_id,
        "status": ride["status"],
        "passengers": ride["passengers"],
        "seats_available": ride["seats_available"]
    })

# Messaging APIs

@app.route("/api/messages/send", methods=["POST"])
def send_message():
    data = request.json
    required_fields = {"sender_id", "receiver_id", "ride_id", "content"}
    if not all(field in data for field in required_fields):
        abort(400, description="Missing message fields")
    if data["sender_id"] not in users or data["receiver_id"] not in users:
        abort(404, description="Sender or receiver not found")
    if data["ride_id"] not in rides:
        abort(404, description="Ride not found")
    message_id = generate_id()
    messages[message_id] = {
        "id": message_id,
        "sender_id": data["sender_id"],
        "receiver_id": data["receiver_id"],
        "ride_id": data["ride_id"],
        "content": data["content"],
        "timestamp": datetime.utcnow().isoformat(),
        "read": False
    }
    return jsonify({"message_id": message_id}), 201

@app.route("/api/messages/<user_id>", methods=["GET"])
def get_messages(user_id):
    if user_id not in users:
        abort(404, description="User not found")
    user_messages = [m for m in messages.values() if m["receiver_id"] == user_id]
    return jsonify({"messages": user_messages})

# Payment Processing Endpoints (simplified)

@app.route("/api/payments/process", methods=["POST"])
def process_payment():
    data = request.json
    required_fields = {"payer_id", "ride_id", "amount", "method"}
    if not all(field in data for field in required_fields):
        abort(400, description="Missing payment fields")
    if data["payer_id"] not in users:
        abort(404, description="Payer not found")
    if data["ride_id"] not in rides:
        abort(404, description="Ride not found")
    if not isinstance(data["amount"], (int, float)) or data["amount"] <= 0:
        abort(400, description="Invalid payment amount")
    payment_id = generate_id()
    payments[payment_id] = {
        "id": payment_id,
        "payer_id": data["payer_id"],
        "ride_id": data["ride_id"],
        "amount": data["amount"],
        "method": data["method"],
        "status": "completed",
        "timestamp": datetime.utcnow().isoformat()
    }
    return jsonify({"payment_id": payment_id, "status": "completed"})

# Admin Tools APIs

@app.route("/api/admin/logs", methods=["GET"])
def get_admin_logs():
    # For demo, no authentication for admin
    return jsonify({"logs": admin_logs})

@app.route("/api/admin/users", methods=["GET"])
def list_users():
    return jsonify({"users": list(users.values())})

@app.route("/api/admin/rides", methods=["GET"])
def list_rides():
    return jsonify({"rides": list(rides.values())})

@app.route("/api/admin/reports", methods=["POST"])
def create_report():
    data = request.json
    required_fields = {"reporter_id", "reported_user_id", "reason", "details"}
    if not all(field in data for field in required_fields):
        abort(400, description="Missing report fields")
    if data["reporter_id"] not in users or data["reported_user_id"] not in users:
        abort(404, description="User not found")
    report_id = generate_id()
    log_admin_action("user_report", {
        "report_id": report_id,
        "reporter_id": data["reporter_id"],
        "reported_user_id": data["reported_user_id"],
        "reason": data["reason"],
        "details": data["details"]
    })
    return jsonify({"report_id": report_id, "message": "Report submitted"})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)