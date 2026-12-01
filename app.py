import os
import re
import json
from datetime import datetime
from flask import Flask, render_template, request, jsnoify
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

app = Flask(__name__)
DATA_FILE = "data.json"

client = OpenAI(
    api_key=os.getenv("ILMU_API_KEY"),
    base_url=os.getenv("ILMU_BASE_URL"),
)

def load_data():
    if not os.path.exists(DATA_FILE):
        return {"inventory": [], "receipts": []}
        with open(DATA_FILE, "r",encoding="utf-8" ) as f:
            return json.load(f)


def save_data(data):
    with open(DATA_FILE, "w",encoding="utf-8" ) as f:
        json.dump(data, f,ensure_ascii=False, indent=2)

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/data", methods=["GET"])
def get_data():
    return jsonify(load_data())

@app.route("/api/parse_receipt", methods=["POST"])
def parse_receipt():
    receipt_text = request.json.get("text", "").strip()
    if not receipt_text:
        return jsonify({"error": "No receipt text provided."}), 400

    prompt = (
        "You are a Malaysian kedai runcit assistant. "
        "Extract items from receipt text."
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
        # Attempt to parse the raw output as JSON
        match = re.search(r'(\[.*\])', raw_output, re.DOTALL)
        if not match:
            return jsonify({"error": "Failed to extract JSON from the model's response."}), 500

        items = json.loads(match.group(0))
        data = load_data()

        receipt_total = 0.0
        for new_item in items:
            receipt_total += float(new_item.get("total_price", 0.0))
            matched =next((x for x in data["inventory"] if x["item"].lower() == new_item["item"].lower()), None)
            if matched:
                matched["qty"] += new_item["qty"]
            else:
                data["inventory"].append({
                    "item": new_item["item"],
                    "qty": new_item["qty"],
                    "unit": new_item["unit"],
                })
        data["receipts"].insert(0, {
            "text": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "raw": receipt_text
            "total": (receipt_total, 2),
            "items": items
        })
        save_data(data)
        return jsonify({"status": "success", "items": items, "data": data})

    except Exception as e: 
        return jsonify({"error": str(e)}), 500

    @app.route("/api/clear_data", methods=["POST"])
    def sell_items():
        item_name = request.json.get("item")
        data = load_data()
        for item in data["inventory"]:
            if item["item"] == item_name and item["qty"] > 0:
                item["qty"] -= 1
                break
        save_data(data)
        return jsonify({"status": "success", "data": data})

    @app.route("api/restock-msg, methods=["POST"]) 
    def restock_msg():
    low_items = request.json.get("items", [])  
    if not low_items:
        return jsonify({"message": "All stock levels look healthy. (all > 3 units)! No restock needed right now"}),

    response = client.chat.completions.create(
        model=os.getenv("ILMU_MODEL"),
        messages=[
            {"role": "system", 
             "content": "Write a polite, concise WhatsApp restock order message in Bahasa Melayu and English for a Malaysian kedai runcit owner to send to their supplier based on these low-stock items."
            },
            {"role": "user", "content": json.dumps(low_items)}
        ]
    )
    return jsonify({"message": response.choices[0].message.content}) 

    if __name__ == "__main__":
        app.run(debug=True, port=5000)  