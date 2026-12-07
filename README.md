# SettleLah — Smart Kedai OS

**SettleLah** is a lightweight, AI-powered inventory, price-watch, and *hutang* (credit tab) management web app built specifically for traditional Malaysian *kedai runcit* (neighborhood grocery store) owners.

## Live Demo
- **Web App:** `<https://settlelah.onrender.com/>`
- **One-Click Demo:** Click **"Try Demo Store"** on the login page (or sign in with `demo@settlelah.my` / `Demo@1234`).
- *Note: Hosted on Render's free tier — the first load may take ~30 seconds to wake up.*

## The Problem
Many neighborhood grocery stores in Malaysia still rely on paper notebooks to record daily stock, supplier bills, and customer *hutang*. As a result, shop owners often:
- Miss silent supplier price hikes that shrink profit margins.
- Run out of fast-moving items unexpectedly.
- Lose track of unpaid customer tabs or feel awkward sending manual reminders.

## Key Features
- **Multilingual Quick Entry (Text, Voice & Receipt Scan):** Type, speak, or snap a photo of a supplier receipt in English, Bahasa Melayu, or Manglish. Powered by **ILMUcode**, SettleLah automatically parses a single note into restocks, sales deductions, and new *hutang* entries.
- **Merchant Dashboard & Daily Summary:** Track Restock Spend, Low Stock alerts, Supplier Price Watch, and Unpaid Hutang at a glance, plus generate a concise AI executive briefing.
- **Product Catalog & Stock Control:** Manage products with photos, restock dates, quick `-1 / +1` stock adjustments, and automatic suggested retail prices (20% margin reference).
- **One-Click Bilingual WhatsApp Messages:** Instantly draft polite Bahasa Melayu + English WhatsApp restock orders for suppliers and gentle *hutang* reminders for regular customers.
- **Practical Daily UX:** Supports Dark & Light themes, customizable low-stock alert thresholds, cascading global location selectors (Country → State → City with A–Z filter), and one-click CSV report export.

## Tech Stack
- **Backend:** Python, Flask, Gunicorn, Werkzeug
- **Frontend:** HTML5, Tailwind CSS, Vanilla JavaScript, Web Speech API
- **AI Engine:** ILMUcode (via OpenAI-compatible Python SDK)
- **Deployment:** Render

## Local Setup
1. Clone the repository:
   ```bash
   git clone [https://github.com/KohMengWen/Jom-Bina-Hackathon.git](https://github.com/KohMengWen/Jom-Bina-Hackathon.git)
   cd Jom-Bina-Hackathon