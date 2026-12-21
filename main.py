import os
import json
import time
import re
import difflib
from datetime import date
import requests

TOKEN = os.getenv("RUBIKA_TOKEN", "").strip()
API = f"https://botapi.rubika.ir/v3/{TOKEN}" if TOKEN else ""
SUPPORT = "@Janngannde"
FREE_DAILY_LIMIT = 100
DATA_FILE = "gt_gpt_data.json"
OFFSET_FILE = "rubika_offset.txt"

FALLBACK = (
    "برای دریافت پاسخ این سؤال، لطفاً به پشتیبانی استودیو GT مراجعه کنید:\\n"
    f"{SUPPORT}\\n"
    "ساعات پاسخ‌گویی: هر روز از ۹ صبح تا ۹ شب"
)

CERTIFICATE_ANSWER = (
    "سلام و درود\\n"
    "برای مدرک؛\\n"
    "لطفا جهت دریافت (نمونه،تعرفه،مدت،استعلام) به:\\n\\n"
    "✅️آی دی:(تلگرام/واتساپ/روبیکا/ایتا/بله/سروش)\\n\\n"
    "🤳@pardis_daneshgahi\\n\\n"
    "📞 099-11455-279\\n\\n"
    "✔️حتما منتظر پیام شما هستیم🙏"
)

WELCOME = (
    "سلام! به ربات GT GPT، محصول استودیو GT خوش آمدید.\n"
    "سؤال خود را ارسال کنید تا راهنمایی‌تان کنم.\n\n"
    f"پشتیبانی: {SUPPORT}\n"
    "ساعات پاسخ‌گویی: هر روز از ۹ صبح تا ۹ شب"
)

# پاسخ‌ها را فقط پس از تأیید رسمی استودیو GT کامل کنید.
ANSWERS = {
    "سلام": WELCOME,
    "درود": WELCOME,
    "خوبی": "ممنون، خوبم! شما چطورید؟ چه سؤالی دارید؟",
    "چه مدرکی دارید": CERTIFICATE_ANSWER,
    "مدرک چی دارید": CERTIFICATE_ANSWER,
    "مدرک": CERTIFICATE_ANSWER,
    "مدارک": CERTIFICATE_ANSWER,
    "ثبت نام": FALLBACK,
    "شهریه": FALLBACK,
    "اعتبار مدرک": FALLBACK,
    "پشتیبانی": (
        f"برای ارتباط با پشتیبانی استودیو GT به {SUPPORT} پیام دهید.\n"
        "ساعات پاسخ‌گویی: هر روز از ۹ صبح تا ۹ شب"
    ),
    "راهنما": "سؤال خود را به زبان ساده بنویسید. برای ارتباط با پشتیبانی، «پشتیبانی» را ارسال کنید.",
    "شروع": WELCOME,
}

def normalize(text):
    text = (text or "").strip().lower()
    text = text.replace("ي", "ی").replace("ك", "ک")
    text = text.replace("ۀ", "ه").replace("ة", "ه")
    text = re.sub(r"[\u064B-\u065F\u0670]", "", text)
    text = text.replace("‌", " ")
    text = re.sub(r"[^\w\s]", " ", text)
    text = re.sub(r"\s+", " ", text)
    # چند غلط املایی پرتکرار
    text = text.replace("مذرک", "مدرک").replace("مدرگ", "مدرک")
    return text.strip()

NORMALIZED_ANSWERS = {normalize(k): v for k, v in ANSWERS.items()}

def answer_for(text):
    q = normalize(text)
    if not q:
        return "لطفاً سؤال خود را بنویسید."
    if q in NORMALIZED_ANSWERS:
        return NORMALIZED_ANSWERS[q]

    # تطبیق نزدیک برای عبارت‌های مشابه و غلط‌های کوچک تایپی
    keys = list(NORMALIZED_ANSWERS.keys())
    match = difflib.get_close_matches(q, keys, n=1, cutoff=0.68)
    if match:
        return NORMALIZED_ANSWERS[match[0]]

    # اگر عبارت شامل کلیدواژه‌های شناخته‌شده باشد
    if "مدرک" in q or "مدارک" in q:
        return CERTIFICATE_ANSWER
    if "ثبت نام" in q or "نام نویسی" in q:
        return FALLBACK
    if "شهریه" in q or "هزینه" in q:
        return FALLBACK
    if "اعتبار" in q:
        return FALLBACK
    return FALLBACK

def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default

def save_json(path, value):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)

def send_message(chat_id, text):
    url = f"{API}/sendMessage"
    response = requests.post(url, json={"chat_id": str(chat_id), "text": text}, timeout=25)
    response.raise_for_status()
    result = response.json()
    if result.get("status") not in (None, "OK"):
        raise RuntimeError(f"Rubika API error: {result}")
    return result

def get_updates(offset_id=None):
    url = f"{API}/getUpdates"
    payload = {"limit": 100}
    if offset_id:
        payload["offset_id"] = offset_id
    response = requests.post(url, json=payload, timeout=35)
    response.raise_for_status()
    result = response.json()
    if result.get("status") not in (None, "OK"):
        raise RuntimeError(f"Rubika API error: {result}")
    data = result.get("data", result)
    return data.get("updates", []), data.get("next_offset_id")

def get_offset():
    try:
        return open(OFFSET_FILE, "r", encoding="utf-8").read().strip() or None
    except OSError:
        return None

def set_offset(value):
    if value:
        with open(OFFSET_FILE, "w", encoding="utf-8") as f:
            f.write(str(value))

def allowed_to_message(user_id):
    # سهمیه روزانه ۱۰۰ پیام؛ فهرست کاربران ویژه بعداً از پنل تنظیم می‌شود.
    premium_ids = {
        x.strip() for x in os.getenv("PREMIUM_USER_IDS", "").split(",") if x.strip()
    }
    if str(user_id) in premium_ids:
        return True, None

    db = load_json(DATA_FILE, {})
    today = date.today().isoformat()
    key = f"{today}:{user_id}"
    count = int(db.get(key, 0))
    if count >= FREE_DAILY_LIMIT:
        return False, (
            "سهمیه رایگان امروز شما (۱۰۰ پیام) تمام شده است.\n"
            "برای راهنمایی درباره اشتراک ویژه با پشتیبانی استودیو GT تماس بگیرید: "
            f"{SUPPORT}"
        )
    db[key] = count + 1
    # پاک‌سازی شمارنده‌های روزهای قبل
    db = {k: v for k, v in db.items() if k.startswith(today + ":")}
    save_json(DATA_FILE, db)
    return True, None

def handle_update(item):
    update = item.get("update", item)
    if update.get("type") != "NewMessage":
        return
    message = update.get("new_message") or {}
    text = message.get("text") or ""
    chat_id = update.get("chat_id") or message.get("chat_id")
    user_id = message.get("sender_id") or update.get("sender_id") or chat_id
    if not chat_id or not text:
        return

    permitted, limit_message = allowed_to_message(user_id)
    if not permitted:
        send_message(chat_id, limit_message)
        return
    send_message(chat_id, answer_for(text))

def main():
    if not TOKEN:
        raise SystemExit(
            "خطا: متغیر محرمانه RUBIKA_TOKEN تنظیم نشده است. "
            "توکن را در بخش متغیرهای محرمانه سرور وارد کنید."
        )
    print("GT GPT شروع به کار کرد.")
    offset_id = get_offset()

    while True:
        try:
            updates, next_offset_id = get_updates(offset_id)
            for item in updates:
                try:
                    handle_update(item)
                except Exception as exc:
                    print("خطا در پردازش پیام:", type(exc).__name__, str(exc))
            if next_offset_id:
                offset_id = next_offset_id
                set_offset(offset_id)
            if not updates:
                time.sleep(3)
        except requests.RequestException as exc:
            print("خطای ارتباط با روبیکا:", str(exc))
            time.sleep(5)
        except Exception as exc:
            print("خطای پیش‌بینی‌نشده:", type(exc).__name__, str(exc))
            time.sleep(5)

if __name__ == "__main__":
    main()
