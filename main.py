
import os
import re
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)

TOKEN = os.getenv("RUBIKA_TOKEN")
BASE_URL = f"https://botapi.rubika.ir/v3/{TOKEN}"

WELCOME = "سلام و درود! به ربات GT GPT خوش آمدید. 🌹"

MADAREK = """سلام و درود
 برای مدرک؛
لطفا جهت دریافت (نمونه،تعرفه،مدت،استعلام) به:

✅️آی دی:(تلگرام/واتساپ/روبیکا/ایتا/بله/سروش)

🤳@pardis_daneshgahi

📞 099-11455-279

✔️حتما منتظر پیام شما هستیم🙏"""

GOODBYE = "به امید دیدار! موفق و سربلند باشید. 🌹"
GOODNIGHT = "شب شما بخیر، خواب‌های قشنگ ببینید. 🌙"
REGISTER = "لطفاً برای راهنمایی ثبت‌نام با پشتیبانی استودیو GT تماس بگیرید: @Janngannde"
UNKNOWN = "برای دریافت پاسخ این سؤال، لطفاً به پشتیبانی استودیو GT مراجعه کنید."

def normalize(text):
    text = str(text or "").strip().lower()
    text = text.replace("ي", "ی").replace("ك", "ک")
    text = text.replace("‌", " ").replace("ۀ", "ه")
    text = re.sub(r"[^\w\s]", " ", text)
    return " ".join(text.split())

def get_answer(text):
    t = normalize(text)

    if t in ["شروع", "/start", "start", "سلام", "درود"]:
        return WELCOME

    if "مدرک" in t or "مدارك" in t:
        return MADAREK

    if "خداحافظ" in t or "خدانگهدار" in t:
        return GOODBYE

    if "شب بخیر" in t or "شبخير" in t:
        return GOODNIGHT

    if "ثبت نام" in t or "ثبتنام" in t:
        return REGISTER

    return UNKNOWN

def send_message(chat_id, text):
    url = f"{BASE_URL}/sendMessage"
    response = requests.post(
        url,
        json={"chat_id": chat_id, "text": text},
        timeout=20
    )
    response.raise_for_status()
    result = response.json()
    if result.get("status") != "OK":
        raise RuntimeError("Rubika sendMessage failed")

@app.route("/", methods=["GET"])
def home():
    return "GT GPT is running"

@app.route("/rubika-webhook", methods=["POST"])
def rubika_webhook():
    body = request.get_json(silent=True) or {}
    update = body.get("update", body)

    if update.get("type") != "NewMessage":
        return jsonify({"ok": True})

    message = update.get("new_message") or {}
    if message.get("sender_type") == "Bot":
        return jsonify({"ok": True})

    chat_id = update.get("chat_id")
    text = message.get("text", "")

    if chat_id and text:
        send_message(chat_id, get_answer(text))

    return jsonify({"ok": True})

def register_webhook():
    if not TOKEN:
        print("RUBIKA_TOKEN is missing")
        return

    service_url = os.getenv("RENDER_EXTERNAL_URL")
    if not service_url:
        print("Render URL is not available yet")
        return

    webhook_url = service_url.rstrip("/") + "/rubika-webhook"

    response = requests.post(
        f"{BASE_URL}/updateBotEndpoints",
        json={
            "url": webhook_url,
            "type": "ReceiveUpdate"
        },
        timeout=20
    )
    response.raise_for_status()

    result = response.json()
    if result.get("status") != "OK":
        print("Webhook registration failed:", result)
    else:
        print("GT GPT webhook registered")

register_webhook()
