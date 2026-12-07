import os
import re
import io
import csv
import json
import base64
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, jsonify, session, Response, send_file
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

app = Flask(__name__)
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
    if "users" not in db:
        db = {"users": {}, "stores": {}}
    return db


def save_db(db):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)


def ensure_demo_account():
    db = load_db()
    demo_email = "demo@settlelah.my"
    if demo_email not in db["users"]:
        db["users"][demo_email] = {
            "first_name": "Ahmad",
            "last_name": "Razak",
            "gender": "Male",
            "dob": "1985-06-15",
            "email": demo_email,
            "store_name": "Kedai Runcit Bahagia",
            "country": "Malaysia",
            "state": "Melaka",
            "city": "Ayer Keroh",
            "postcode": "75450",
            "password": generate_password_hash("Demo@1234"),
        }
        db["stores"][demo_email] = {
            "settings": {"low_stock_threshold": 3},
            "inventory": [
                {
                    "id": 1001,
                    "item": "Milo 1kg",
                    "qty": 2,
                    "unit": "carton",
                    "last_unit_price": 24.00,
                    "price_alert": "+RM1.50 ↑",
                    "last_restocked": "2026-12-04",
                    "image": "",
                },
                {
                    "id": 1002,
                    "item": "Kicap Kipas Udang",
                    "qty": 8,
                    "unit": "bottle",
                    "last_unit_price": 6.50,
                    "price_alert": "",
                    "last_restocked": "2026-12-02",
                    "image": "",
                },
                {
                    "id": 1003,
                    "item": "Beras Super 10kg",
                    "qty": 3,
                    "unit": "bag",
                    "last_unit_price": 38.00,
                    "price_alert": "",
                    "last_restocked": "2026-12-03",
                    "image": "",
                },
                {
                    "id": 1004,
                    "item": "Maggi Kari 5-Pack",
                    "qty": 12,
                    "unit": "pack",
                    "last_unit_price": 5.20,
                    "price_alert": "",
                    "last_restocked": "2026-12-01",
                    "image": "",
                },
            ],
            "receipts": [
                {"time": "2026-12-04 14:20", "raw": "2 cartons Milo 1kg RM48.00", "total": 48.00, "type": "Restock"},
                {"time": "2026-12-03 10:15", "raw": "3 bags Beras Super 10kg RM114.00", "total": 114.00, "type": "Restock"},
                {"time": "2026-12-02 16:40", "raw": "8 bottles Kicap Kipas Udang RM52.00", "total": 52.00, "type": "Restock"},
                {"time": "2026-12-01 09:30", "raw": "12 packs Maggi Kari RM62.40", "total": 62.40, "type": "Restock"},
            ],
            "hutang": [
                {"id": 1, "customer": "Uncle Lim", "items": "2 bags Beras 10kg", "amount": 76.00, "date": "2026-12-03", "paid": False},
                {"id": 2, "customer": "Kak Siti", "items": "1 carton Milo 1kg", "amount": 25.00, "date": "2026-12-04", "paid": False},
            ],
        }
        else:
        # Ensure demo password always matches even if an old data.json was pushed
        db["users"][demo_email]["password"] = generate_password_hash("Demo@1234")
        save_db(db)


ensure_demo_account()


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_email" not in session:
            return jsonify({"error": "Unauthorized. Please login first."}), 401
        return f(*args, **kwargs)
    return decorated


def get_current_store_data():
    db = load_db()
    email = session["user_email"]
    if email not in db["stores"]:
        db["stores"][email] = {"settings": {"low_stock_threshold": 3}, "inventory": [], "receipts": [], "hutang": []}
        save_db(db)
    store = db["stores"][email]
    store.setdefault("settings", {"low_stock_threshold": 3})
    store.setdefault("inventory", [])
    store.setdefault("receipts", [])
    store.setdefault("hutang", [])
    for idx, item in enumerate(store["inventory"]):
        item.setdefault("id", int(datetime.now().timestamp() * 1000) + idx)
        item.setdefault("last_restocked", datetime.now().strftime("%Y-%m-%d"))
        item.setdefault("image", "")
    return db, store


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/bg-wallpaper")
def bg_wallpaper():
    base_name = "pexels-umar-mukhtar-703539-1538177"
    for folder in ["static", "."]:
        for ext in [".jpg", ".jpeg", ".png", ".webp"]:
            candidate = os.path.join(folder, base_name + ext)
            if os.path.exists(candidate):
                return send_file(candidate)
    return ("", 404)


@app.route("/api/brand-logo")
def brand_logo():
    for base_name in ["logo", "e56ea8ac"]:
        for folder in ["static", "."]:
            for ext in [".jpeg", ".jpg", ".png", ".webp"]:
                candidate = os.path.join(folder, base_name + ext)
                if os.path.exists(candidate):
                    return send_file(candidate)
    return ("", 404)


# ==================== Auth Routes ====================

@app.route("/api/me", methods=["GET"])
def get_me():
    if "user_email" not in session:
        return jsonify({"logged_in": False})
    db = load_db()
    email = session["user_email"]
    u = db["users"].get(email, {})
    return jsonify({
        "logged_in": True,
        "email": email,
        "first_name": u.get("first_name", ""),
        "last_name": u.get("last_name", ""),
        "store_name": u.get("store_name", "My Kedai"),
        "country": u.get("country", ""),
        "state": u.get("state", ""),
        "city": u.get("city", ""),
        "postcode": u.get("postcode", ""),
    })


@app.route("/api/register", methods=["POST"])
def register():
    req = request.json or {}
    first_name = req.get("first_name", "").strip()
    last_name = req.get("last_name", "").strip()
    gender = req.get("gender", "").strip()
    dob = req.get("dob", "").strip()
    email = req.get("email", "").strip().lower()
    store_name = req.get("store_name", "").strip()
    country = req.get("country", "").strip()
    state = req.get("state", "").strip()
    city = req.get("city", "").strip()
    postcode = req.get("postcode", "").strip()
    password = req.get("password", "").strip()
    confirm_password = req.get("confirm_password", "").strip()

    required_fields = {
        "First Name": first_name,
        "Last Name": last_name,
        "Gender": gender,
        "Date of Birth": dob,
        "Email": email,
        "Store Name": store_name,
        "Country": country,
        "State": state,
        "City": city,
        "Postcode": postcode,
        "Password": password,
        "Confirm Password": confirm_password,
    }
    for label, val in required_fields.items():
        if not val:
            return jsonify({"error": f"{label} is required."}), 400

    if "@" not in email or "." not in email:
        return jsonify({"error": "Please enter a valid email address."}), 400

    if not re.match(r"^\d{4}-\d{2}-\d{2}$", dob):
        return jsonify({"error": "Date of Birth must be in YYYY-MM-DD format."}), 400

    if (
        len(password) < 6
        or not re.search(r"[A-Z]", password)
        or not re.search(r"\d", password)
        or not re.search(r"[^A-Za-z0-9]", password)
    ):
        return jsonify({
            "error": "Password must be at least 6 characters and include an uppercase letter (A-Z), a number (0-9), and a special character."
        }), 400

    if password != confirm_password:
        return jsonify({"error": "Password and Confirm Password do not match."}), 400

    db = load_db()
    if email in db["users"]:
        return jsonify({"error": "This email is already registered. Please login instead."}), 400

    db["users"][email] = {
        "first_name": first_name,
        "last_name": last_name,
        "gender": gender,
        "dob": dob,
        "email": email,
        "store_name": store_name,
        "country": country,
        "state": state,
        "city": city,
        "postcode": postcode,
        "password": generate_password_hash(password),
    }
    db["stores"][email] = {"settings": {"low_stock_threshold": 3}, "inventory": [], "receipts": [], "hutang": []}
    save_db(db)

    session["user_email"] = email
    return jsonify({
        "status": "success",
        "email": email,
        "first_name": first_name,
        "last_name": last_name,
        "store_name": store_name,
        "country": country,
        "state": state,
        "city": city,
        "postcode": postcode,
    })


@app.route("/api/login", methods=["POST"])
def login():
    req = request.json or {}
    email = req.get("email", "").strip().lower()
    password = req.get("password", "").strip()
    if not email or not password:
        return jsonify({"error": "Email and password are required."}), 400

    db = load_db()
    user = db["users"].get(email)
    if not user or not check_password_hash(user["password"], password):
        return jsonify({"error": "Invalid email or password."}), 401

    session["user_email"] = email
    return jsonify({
        "status": "success",
        "email": email,
        "first_name": user.get("first_name", ""),
        "last_name": user.get("last_name", ""),
        "store_name": user.get("store_name", "My Kedai"),
        "country": user.get("country", ""),
        "state": user.get("state", ""),
        "city": user.get("city", ""),
        "postcode": user.get("postcode", ""),
    })


@app.route("/api/logout", methods=["POST"])
def logout():
    session.pop("user_email", None)
    return jsonify({"status": "success"})


# ==================== Data, Profile & Settings Routes ====================

@app.route("/api/data", methods=["GET"])
@login_required
def get_data():
    _, store_data = get_current_store_data()
    return jsonify(store_data)


@app.route("/api/profile/update", methods=["POST"])
@login_required
def update_profile():
    req = request.json or {}
    db = load_db()
    current_email = session["user_email"]
    user = db["users"].get(current_email)
    if not user:
        return jsonify({"error": "User not found."}), 404

    new_email = req.get("email", current_email).strip().lower()
    if not new_email or "@" not in new_email or "." not in new_email:
        return jsonify({"error": "Please enter a valid email address."}), 400

    if new_email != current_email:
        if new_email in db["users"]:
            return jsonify({"error": "This email is already in use by another account."}), 400
        db["users"][new_email] = db["users"].pop(current_email)
        if current_email in db["stores"]:
            db["stores"][new_email] = db["stores"].pop(current_email)
        session["user_email"] = new_email
        user = db["users"][new_email]

    user["first_name"] = req.get("first_name", user.get("first_name", "")).strip()
    user["last_name"] = req.get("last_name", user.get("last_name", "")).strip()
    user["email"] = new_email
    user["country"] = req.get("country", user.get("country", "")).strip()
    user["state"] = req.get("state", user.get("state", "")).strip()
    user["city"] = req.get("city", user.get("city", "")).strip()
    user["postcode"] = req.get("postcode", user.get("postcode", "")).strip()

    save_db(db)
    return jsonify({
        "status": "success",
        "user": {
            "email": user["email"],
            "first_name": user["first_name"],
            "last_name": user["last_name"],
            "store_name": user.get("store_name", "My Kedai"),
            "country": user["country"],
            "state": user["state"],
            "city": user["city"],
            "postcode": user["postcode"],
        },
    })


@app.route("/api/settings/update", methods=["POST"])
@login_required
def update_settings():
    req = request.json or {}
    db, store = get_current_store_data()
    email = session["user_email"]

    if req.get("store_name", "").strip():
        db["users"][email]["store_name"] = req["store_name"].strip()
    if req.get("low_stock_threshold") is not None:
        store["settings"]["low_stock_threshold"] = max(1, int(req["low_stock_threshold"]))

    save_db(db)
    return jsonify({
        "status": "success",
        "store_name": db["users"][email]["store_name"],
        "data": store,
    })


# ==================== Product & Stock Routes ====================

@app.route("/api/products/add", methods=["POST"])
@login_required
def add_product():
    req = request.json or {}
    name = req.get("item", "").strip()
    if not name:
        return jsonify({"error": "Product name is required."}), 400

    qty = max(0, round(float(req.get("qty", 0)), 2))
    unit = req.get("unit", "pcs").strip() or "pcs"
    cost = max(0.0, round(float(req.get("last_unit_price", 0) or 0), 2))
    last_restocked = req.get("last_restocked", "").strip() or datetime.now().strftime("%Y-%m-%d")
    image = req.get("image", "").strip()

    db, store = get_current_store_data()
    new_prod = {
        "id": int(datetime.now().timestamp() * 1000),
        "item": name,
        "qty": qty,
        "unit": unit,
        "last_unit_price": cost,
        "price_alert": "",
        "last_restocked": last_restocked,
        "image": image,
    }
    store["inventory"].insert(0, new_prod)
    save_db(db)
    return jsonify({"status": "success", "data": store})


@app.route("/api/products/edit", methods=["POST"])
@login_required
def edit_product():
    req = request.json or {}
    prod_id = req.get("id")
    name = req.get("item", "").strip()
    if not name:
        return jsonify({"error": "Product name is required."}), 400

    db, store = get_current_store_data()
    for p in store["inventory"]:
        if p.get("id") == prod_id:
            p["item"] = name
            p["qty"] = max(0, round(float(req.get("qty", p["qty"])), 2))
            p["unit"] = req.get("unit", p.get("unit", "pcs")).strip() or "pcs"
            p["last_unit_price"] = max(0.0, round(float(req.get("last_unit_price", 0) or 0), 2))
            p["last_restocked"] = req.get("last_restocked", "").strip() or p.get("last_restocked", datetime.now().strftime("%Y-%m-%d"))
            if "image" in req and req["image"] is not None:
                p["image"] = req["image"]
            break
    save_db(db)
    return jsonify({"status": "success", "data": store})


@app.route("/api/products/restock", methods=["POST"])
@login_required
def restock_product():
    req = request.json or {}
    prod_id = req.get("id")
    add_qty = max(1, round(float(req.get("add_qty", 1)), 2))
    total_cost = max(0.0, round(float(req.get("total_cost", 0) or 0), 2))
    today = datetime.now().strftime("%Y-%m-%d")
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

    db, store = get_current_store_data()
    for p in store["inventory"]:
        if p.get("id") == prod_id:
            p["qty"] = round(p["qty"] + add_qty, 2)
            p["last_restocked"] = today
            if total_cost > 0:
                new_unit_price = round(total_cost / add_qty, 2)
                old_price = float(p.get("last_unit_price", 0.0))
                if old_price > 0 and new_unit_price > old_price:
                    p["price_alert"] = f"+RM{round(new_unit_price - old_price, 2):.2f} ↑"
                else:
                    p["price_alert"] = ""
                p["last_unit_price"] = new_unit_price
                store["receipts"].insert(0, {
                    "time": now_str,
                    "raw": f"Restocked {add_qty} {p.get('unit','pcs')} {p['item']} (RM{total_cost:.2f})",
                    "total": total_cost,
                    "type": "Restock",
                })
            break
    save_db(db)
    return jsonify({"status": "success", "data": store})


@app.route("/api/inventory/update", methods=["POST"])
@login_required
def update_inventory_item():
    req = request.json or {}
    prod_id = req.get("id")
    delta = float(req.get("delta", 0))
    db, store = get_current_store_data()
    for item in store["inventory"]:
        if item.get("id") == prod_id:
            item["qty"] = max(0, round(item["qty"] + delta, 2))
            if delta > 0:
                item["last_restocked"] = datetime.now().strftime("%Y-%m-%d")
            break
    save_db(db)
    return jsonify({"status": "success", "data": store})


@app.route("/api/inventory/delete", methods=["POST"])
@login_required
def delete_inventory_item():
    prod_id = (request.json or {}).get("id")
    db, store = get_current_store_data()
    store["inventory"] = [i for i in store["inventory"] if i.get("id") != prod_id]
    save_db(db)
    return jsonify({"status": "success", "data": store})


# ==================== AI Entry, Scan, Briefing & WhatsApp Routes ====================

def apply_parsed_actions(parsed, raw_label):
    db, store = get_current_store_data()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    today = datetime.now().strftime("%Y-%m-%d")

    restocks = parsed.get("restocks", [])
    if restocks:
        receipt_total = 0.0
        for idx, r in enumerate(restocks):
            qty = float(r.get("qty", 1))
            total_p = float(r.get("total_price", 0.0))
            unit_price = round(total_p / qty, 2) if qty > 0 and total_p > 0 else 0.0
            receipt_total += total_p

            matched = next((x for x in store["inventory"] if x["item"].lower() == r["item"].lower()), None)
            if matched:
                old_price = float(matched.get("last_unit_price", 0.0))
                if unit_price > 0 and old_price > 0 and unit_price > old_price:
                    matched["price_alert"] = f"+RM{round(unit_price - old_price, 2):.2f} ↑"
                elif unit_price > 0:
                    matched["price_alert"] = ""
                if unit_price > 0:
                    matched["last_unit_price"] = unit_price
                matched["qty"] = round(matched["qty"] + qty, 2)
                matched["last_restocked"] = today
            else:
                store["inventory"].insert(0, {
                    "id": int(datetime.now().timestamp() * 1000) + idx,
                    "item": r["item"],
                    "qty": qty,
                    "unit": r.get("unit", "pcs"),
                    "last_unit_price": unit_price,
                    "price_alert": "",
                    "last_restocked": today,
                    "image": "",
                })

        store["receipts"].insert(0, {
            "time": now_str,
            "raw": raw_label,
            "total": round(receipt_total, 2),
            "type": "Restock",
        })

    for s in parsed.get("sales", []):
        qty = float(s.get("qty", 1))
        matched = next(
            (x for x in store["inventory"] if s["item"].lower() in x["item"].lower() or x["item"].lower() in s["item"].lower()),
            None,
        )
        if matched:
            matched["qty"] = max(0, round(matched["qty"] - qty, 2))

    for h in parsed.get("hutang", []):
        store["hutang"].insert(0, {
            "id": int(datetime.now().timestamp() * 1000),
            "customer": h.get("customer", "Regular Customer"),
            "items": h.get("items", "Grocery items"),
            "amount": round(float(h.get("amount", 0.0)), 2),
            "date": today,
            "paid": False,
        })

    save_db(db)
    return store


@app.route("/api/smart-entry", methods=["POST"])
@login_required
def smart_entry():
    text = (request.json or {}).get("text", "").strip()
    if not text:
        return jsonify({"error": "Please enter a receipt or daily note."}), 400

    prompt = (
        "You are an AI assistant for a Malaysian kedai runcit (grocery store). "
        "Analyze the user's input (English, Bahasa Melayu, or Manglish) and categorize actions into JSON with 3 arrays:\n"
        "1. 'restocks': items bought from suppliers to add to stock. Keys: 'item' (str), 'qty' (num), 'unit' (str), 'total_price' (num).\n"
        "2. 'sales': items sold to customers to deduct from stock. Keys: 'item' (str), 'qty' (num).\n"
        "3. 'hutang': credit/unpaid tabs owed by customers. Keys: 'customer' (str), 'items' (str), 'amount' (num).\n"
        "Output ONLY valid raw JSON object with keys 'restocks', 'sales', 'hutang'. NO markdown, NO explanation."
    )
    try:
        response = client.chat.completions.create(
            model=os.getenv("ILMU_MODEL"),
            messages=[{"role": "system", "content": prompt}, {"role": "user", "content": text}],
        )
        raw_output = response.choices[0].message.content.strip()
        match = re.search(r"(\{.*\})", raw_output, re.DOTALL)
        if not match:
            return jsonify({"error": "AI could not parse structured JSON."}), 500
        parsed = json.loads(match.group(0))
        store = apply_parsed_actions(parsed, text)
        return jsonify({"status": "success", "parsed": parsed, "data": store})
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
            "Extract all purchased grocery items from this supplier receipt image. "
            'Output ONLY a valid JSON object: {"restocks": [{"item": str, "qty": num, "unit": str, "total_price": num}], "sales": [], "hutang": []}. '
            "NO markdown, NO summary."
        )
        response = client.chat.completions.create(
            model=os.getenv("ILMU_MODEL"),
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{img_b64}"}},
                    ],
                }
            ],
        )
        raw_output = response.choices[0].message.content.strip()
        match = re.search(r"(\{.*\})", raw_output, re.DOTALL)
        if not match:
            return jsonify({"error": "Could not extract items from image."}), 500
        parsed = json.loads(match.group(0))
        store = apply_parsed_actions(parsed, f"Scanned Receipt ({file.filename})")
        return jsonify({"status": "success", "parsed": parsed, "data": store})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/settle-hutang", methods=["POST"])
@login_required
def settle_hutang():
    hutang_id = (request.json or {}).get("id")
    db, store = get_current_store_data()
    for h in store["hutang"]:
        if h["id"] == hutang_id:
            h["paid"] = True
            break
    save_db(db)
    return jsonify({"status": "success", "data": store})


@app.route("/api/daily-insight", methods=["POST"])
@login_required
def daily_insight():
    _, store = get_current_store_data()
    threshold = store.get("settings", {}).get("low_stock_threshold", 3)
    summary_payload = {
        "low_stock": [i["item"] for i in store["inventory"] if i["qty"] <= threshold],
        "price_hikes": [{"item": i["item"], "hike": i["price_alert"]} for i in store["inventory"] if i.get("price_alert")],
        "unpaid_hutang": [h for h in store["hutang"] if not h.get("paid")],
        "total_skus": len(store["inventory"]),
    }
    try:
        response = client.chat.completions.create(
            model=os.getenv("ILMU_MODEL"),
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a concise business advisor for a Malaysian kedai runcit owner. "
                        "Give a crisp 3-bullet executive briefing in English covering urgent restocks, "
                        "supplier price hikes with retail price advice, and pending hutang. Under 70 words."
                    ),
                },
                {"role": "user", "content": json.dumps(summary_payload)},
            ],
        )
        return jsonify({"insight": response.choices[0].message.content.strip()})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/generate-whatsapp", methods=["POST"])
@login_required
def generate_whatsapp():
    req = request.json or {}
    msg_type = req.get("type", "restock")
    payload = req.get("payload", {})
    if msg_type == "hutang":
        sys_prompt = (
            "Write a friendly, polite WhatsApp payment reminder in Bahasa Melayu and English from a Malaysian kedai runcit owner "
            "to a regular customer about their unpaid tab (hutang). Output ONLY the message ready to send."
        )
    else:
        if not payload:
            return jsonify({"message": "All stock levels look healthy! No restock needed right now."})
        sys_prompt = (
            "Write a polite, concise WhatsApp restock order message in Bahasa Melayu and English for a Malaysian kedai runcit owner "
            "to send to their supplier based on these low-stock items. Output ONLY the message ready to send."
        )

    response = client.chat.completions.create(
        model=os.getenv("ILMU_MODEL"),
        messages=[{"role": "system", "content": sys_prompt}, {"role": "user", "content": json.dumps(payload)}],
    )
    return jsonify({"message": response.choices[0].message.content.strip()})


@app.route("/api/export-csv", methods=["GET"])
@login_required
def export_csv():
    _, store = get_current_store_data()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["=== PRODUCTS & STOCK ==="])
    writer.writerow(["Item", "Qty", "Unit", "Last Unit Cost (RM)", "Last Restocked", "Price Alert"])
    for i in store["inventory"]:
        writer.writerow([i["item"], i["qty"], i.get("unit", "pcs"), i.get("last_unit_price", 0), i.get("last_restocked", ""), i.get("price_alert", "")])
    writer.writerow([])
    writer.writerow(["=== UNPAID HUTANG ==="])
    writer.writerow(["Customer", "Items", "Amount (RM)", "Date", "Status"])
    for h in store["hutang"]:
        writer.writerow([h["customer"], h["items"], h["amount"], h["date"], "Paid" if h.get("paid") else "Unpaid"])
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=SettleLah_Store_Report.csv"},
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)