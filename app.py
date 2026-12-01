import os
import re
import json
import base64
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, jsonify, session
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

app = Flask(__name__)
# 用于加密浏览器登录状态（Session），部署时也可在 .env 设置 FLASK_SECRET_KEY
app.secret_key = os.getenv("FLASK_SECRET_KEY", "settlelah-hackathon-2026-secret-key")
DATA_FILE = "data.json"

client = OpenAI(
    api_key=os.getenv("ILMU_API_KEY"),
    base_url=os.getenv("ILMU_BASE_URL"),
)

def load_db():
    if not os.path.exists(DATA_FILE):
        return {"users": {}, "stores": {}}
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        db = json.load(f)
    # 兼容旧版 data.json 结构
    if "users" not in db:
        db = {"users": {}, "stores": {}}
    return db

def save_db(db):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)

def ensure_demo_account():
    db = load_db()
    if "demo_kedai" not in db["users"]:
        db["users"]["demo_kedai"] = {
            "password": generate_password_hash("demo1234"),
            "store_name": "Kedai Runcit Bahagia"
        }
        db["stores"]["demo_kedai"] = {
            "inventory": [
                {"item": "Milo 1kg", "qty": 2, "unit": "carton"},
                {"item": "Kicap Kipas Udang", "qty": 6, "unit": "bottle"}
            ],
            "receipts": [
                {
                    "time": "2026-12-01 18:30",
                    "raw": "2 cartons Milo 1kg RM45.00, 6 bottles Kicap Kipas Udang RM39.00",
                    "total": 84.00,
                    "items": []
                }
            ]
        }
        save_db(db)

ensure_demo_account()

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "username" not in session:
            return jsonify({"error": "Unauthorized. Please login first."}), 401
        return f(*args, **kwargs)
    return decorated

def get_current_store_data():
    db = load_db()
    username = session["username"]
    if username not in db["stores"]:
        db["stores"][username] = {"inventory": [], "receipts": []}
        save_db(db)
    return db, db["stores"][username]

@app.route("/")
def index():
    return render_template("index.html")

# ==================== 认证接口：检查状态 / 注册 / 登录 / 登出 ====================

@app.route("/api/me", methods=["GET"])
def get_me():
    if "username" not in session:
        return jsonify({"logged_in": False})
    db = load_db()
    username = session["username"]
    user_info = db["users"].get(username, {})
    return jsonify({
        "logged_in": True,
        "username": username,
        "store_name": user_info.get("store_name", username)
    })

@app.route("/api/register", methods=["POST"])
def register():
    req = request.json or {}
    username = req.get("username", "").strip().lower()
    password = req.get("password", "").strip()
    store_name = req.get("store_name", "").strip() or f"{username}'s Kedai"

    if not username or not password:
        return jsonify({"error": "Username and password are required."}), 400
    if len(password) < 4:
        return jsonify({"error": "Password must be at least 4 characters."}), 400

    db = load_db()
    if username in db["users"]:
        return jsonify({"error": "Username already exists. Please login instead."}), 400

    db["users"][username] = {
        "password": generate_password_hash(password),
        "store_name": store_name
    }
    db["stores"][username] = {"inventory": [], "receipts": []}
    save_db(db)

    session["username"] = username
    return jsonify({"status": "success", "username": username, "store_name": store_name})

@app.route("/api/login", methods=["POST"])
def login():
    req = request.json or {}
    username = req.get("username", "").strip().lower()
    password = req.get("password", "").strip()

    db = load_db()
    user = db["users"].get(username)
    if not user or not check_password_hash(user["password"], password):
        return jsonify({"error": "Invalid username or password."}), 401

    session["username"] = username
    return jsonify({
        "status": "success",
        "username": username,
        "store_name": user.get("store_name", username)
    })

@app.route("/api/logout", methods=["POST"])
def logout():
    session.pop("username", None)
    return jsonify({"status": "success"})

# ==================== 业务接口（均按当前登录店铺隔离数据） ====================

@app.route("/api/data", methods=["GET"])
@login_required
def get_data():
    _, store_data = get_current_store_data()
    return jsonify(store_data)

def update_inventory_from_items(items, raw_label):
    db, store_data = get_current_store_data()
    receipt_total = 0.0
    for new_item in items:
        receipt_total += float(new_item.get("total_price", 0.0))
        matched = next((x for x in store_data["inventory"] if x["item"].lower() == new_item["item"].lower()), None)
        if matched:
            matched["qty"] += new_item["qty"]
        else:
            store_data["inventory"].append({
                "item": new_item["item"],
                "qty": new_item["qty"],
                "unit": new_item.get("unit", "pcs"),
            })

    store_data["receipts"].insert(0, {
        "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "raw": raw_label,
        "total": round(receipt_total, 2),
        "items": items
    })
    save_db(db)
    return store_data

@app.route("/api/parse-receipt", methods=["POST"])
@login_required
def parse_receipt():
    receipt_text = request.json.get("text", "").strip()
    if not receipt_text:
        return jsonify({"error": "No receipt text provided."}), 400

    prompt = (
        "You are a Malaysian kedai runcit assistant. "
        "Extract items from receipt text. "
        "Output ONLY a raw JSON array, NO summary, NO explanation, NO markdown. "
        "Each object must have keys: 'item' (string), 'qty' (number), 'unit' (string), 'total_price' (number)."
    )

    try:
        response = client.chat.completions.create(
            model=os.getenv("ILMU_MODEL"),
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": receipt_text}
            ]
        )
        raw_output = response.choices[0].message.content.strip()
        match = re.search(r'(\[.*\])', raw_output, re.DOTALL)
        if not match:
            return jsonify({"error": "Failed to extract JSON from AI response."}), 500

        items = json.loads(match.group(0))
        store_data = update_inventory_from_items(items, receipt_text)
        return jsonify({"status": "success", "items": items, "data": store_data})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/scan-receipt-image", methods=["POST"])
@login_required
def scan_receipt_image():
    if "image" not in request.files:
        return jsonify({"error": "No image uploaded"}), 400
    file = request.files["image"]
    if not file.filename:
        return jsonify({"error": "Empty filename"}), 400

    try:
        img_b64 = base64.b64encode(file.read()).decode("utf-8")
        mime_type = file.mimetype or "image/jpeg"
        prompt = (
            "Extract all purchased grocery items from this receipt image. "
            "Output ONLY a raw JSON array, NO summary, NO markdown. "
            "Each object must have keys: 'item' (string), 'qty' (number), 'unit' (string), 'total_price' (number)."
        )

        response = client.chat.completions.create(
            model=os.getenv("ILMU_MODEL"),
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{img_b64}"}}
                    ]
                }
            ]
        )
        raw_output = response.choices[0].message.content.strip()
        match = re.search(r'(\[.*\])', raw_output, re.DOTALL)
        if not match:
            return jsonify({"error": "Could not read items from image."}), 500

        items = json.loads(match.group(0))
        store_data = update_inventory_from_items(items, f"📷 Scanned Receipt ({file.filename})")
        return jsonify({"status": "success", "items": items, "data": store_data})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/sell-item", methods=["POST"])
@login_required
def sell_items():
    item_name = request.json.get("item")
    db, store_data = get_current_store_data()
    for item in store_data["inventory"]:
        if item["item"] == item_name and item["qty"] > 0:
            item["qty"] -= 1
            break
    save_db(db)
    return jsonify({"status": "success", "data": store_data})

@app.route("/api/restock-msg", methods=["POST"])
@login_required
def restock_msg():
    low_items = request.json.get("items", [])
    if not low_items:
        return jsonify({"message": "All stock levels look healthy (all > 3 units)! No restock needed right now."})

    response = client.chat.completions.create(
        model=os.getenv("ILMU_MODEL"),
        messages=[
            {
                "role": "system",
                "content": (
                    "Write a polite, concise WhatsApp restock order message in Bahasa Melayu and English "
                    "for a Malaysian kedai runcit owner to send to their supplier based on these low-stock items. "
                    "Output ONLY the message text ready to send. Do NOT add conversational remarks or follow-up questions."
                )
            },
            {"role": "user", "content": json.dumps(low_items)}
        ]
    )
    return jsonify({"message": response.choices[0].message.content.strip()})

if __name__ == "__main__":
    app.run(debug=True, port=5000)