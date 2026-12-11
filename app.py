import os
import hmac
import hashlib
import sqlite3
import logging
from datetime import datetime
from flask import Flask, request, jsonify
import requests

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("super-ai-bot")

PAGE_ACCESS_TOKEN = os.getenv("PAGE_ACCESS_TOKEN", "")
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN", "")
APP_SECRET = os.getenv("APP_SECRET", "")
GRAPH_API_VERSION = os.getenv("GRAPH_API_VERSION", "v27.0")
DATABASE_PATH = os.getenv("DATABASE_PATH", "bot.db")
ADMIN_PSID = os.getenv("ADMIN_PSID", "")

AI_API_URL = os.getenv("AI_API_URL", "").rstrip("/")
AI_API_KEY = os.getenv("AI_API_KEY", "")
AI_MODEL = os.getenv("AI_MODEL", "")

def db():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection

def init_db():
    with db() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                event_date TEXT NOT NULL,
                details TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

# Create the local database table when the app is imported by Gunicorn or run directly.
init_db()

def valid_meta_signature(raw_body, signature_header):
    if not APP_SECRET:
        # During initial setup, signature validation is optional.
        # Set APP_SECRET before using the bot publicly.
        return True
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = hmac.new(
        APP_SECRET.encode("utf-8"), raw_body, hashlib.sha256
    ).hexdigest()
    received = signature_header.split("=", 1)[1]
    return hmac.compare_digest(expected, received)

def send_message(recipient_id, text):
    if not PAGE_ACCESS_TOKEN:
        log.error("PAGE_ACCESS_TOKEN is not configured.")
        return
    url = f"https://graph.facebook.com/{GRAPH_API_VERSION}/me/messages"
    try:
        response = requests.post(
            url,
            params={"access_token": PAGE_ACCESS_TOKEN},
            json={
                "recipient": {"id": recipient_id},
                "message": {"text": text[:2000]}
            },
            timeout=15
        )
        if not response.ok:
            log.error("Messenger Send API error: %s", response.text[:500])
    except requests.RequestException:
        log.exception("Could not reach Messenger Send API.")

def get_events():
    with db() as connection:
        rows = connection.execute(
            "SELECT title, event_date, details FROM events ORDER BY event_date LIMIT 10"
        ).fetchall()
    return rows

def add_event(command_text):
    # Format: !add YYYY-MM-DD | Event title | Event details
    try:
        payload = command_text[len("!add"):].strip()
        date_text, title, details = [part.strip() for part in payload.split("|", 2)]
        datetime.strptime(date_text, "%Y-%m-%d")
        if not title or not details:
            raise ValueError("Missing title or details")
        with db() as connection:
            connection.execute(
                "INSERT INTO events(title, event_date, details, created_at) VALUES (?, ?, ?, ?)",
                (title, date_text, details, datetime.utcnow().isoformat())
            )
        return "تمت إضافة الفعالية بنجاح."
    except Exception:
        return (
            "صيغة الأمر غير صحيحة.\n"
            "استخدم:\n"
            "!add 2026-12-25 | عنوان الفعالية | تفاصيل الفعالية"
        )

def events_reply():
    events = get_events()
    if not events:
        return "لا توجد فعاليات معلنة حالياً. تابعنا لمعرفة كل جديد. ✨"
    lines = ["📅 الفعاليات القادمة:"]
    for event in events:
        lines.append(
            f"\n• {event['title']}\n"
            f"التاريخ: {event['event_date']}\n"
            f"التفاصيل: {event['details']}"
        )
    return "\n".join(lines)

def ai_reply(user_text, is_admin=False):
    # Optional OpenAI-compatible Chat Completions endpoint.
    # Configure AI_API_URL, AI_API_KEY and AI_MODEL in the host's secret settings.
    if not (AI_API_URL and AI_API_KEY and AI_MODEL):
        return None
    try:
        response = requests.post(
            f"{AI_API_URL}/chat/completions",
            headers={
                "Authorization": f"Bearer {AI_API_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "model": AI_MODEL,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "أنت SUPER AI BOT، مساعد صفحة Facebook ودود ومرح. أجب باللغة العربية الفصحى دائماً، ولا تستخدم اللهجات العامية. اجعل الردود لطيفة ومختصرة، ويمكنك استخدام إيموجي مناسب باعتدال. "
                            "لا تخترع مواعيد أو أسعاراً أو معلومات عن الفعاليات. "
                            "إذا لم تعرف معلومة، وضّح ذلك بأدب. "
                            + (
                                "أنت تتحدث الآن مع المطور الرئيسي منتصر. خاطبه بعبارة "
                                "'مرحباً بك المطور منتصر 👑💙' عند الترحيب، وساعده في إدارة "
                                "البوت والفعاليات والإعدادات. لا تدّعِ تنفيذ أي إجراء لم تنفذه "
                                "أدوات البوت فعلياً."
                                if is_admin else
                                "لا تمنح المستخدم صلاحيات إدارية ولا تكشف معلومات الإدارة."
                            )
                        )
                    },
                    {"role": "user", "content": user_text[:4000]}
                ],
                "temperature": 0.5
            },
            timeout=25
        )
        response.raise_for_status()
        data = response.json()
        answer = data["choices"][0]["message"]["content"].strip()
        return answer[:1900] if answer else None
    except Exception:
        log.exception("AI provider request failed.")
        return None

def handle_text(sender_id, text):
    cleaned = text.strip()
    lower = cleaned.lower()
    is_admin = bool(ADMIN_PSID) and sender_id == ADMIN_PSID

    # The user can request their own Messenger Page-Scoped ID (PSID).
    if lower in {"معرفي", "معرّفي", "my id"}:
        return f"معرّف حسابك داخل ماسنجر الصفحة (PSID): {sender_id}"

    # Main command menu: a single dot or ".اوامر".
    if lower in {".", ".اوامر", ".أوامر", "اوامر", "أوامر"}:
        return (
            "✨ قائمة فعاليات SUPER AI BOT ✨\n\n"
            "👋 .ترحيب — رسالة ترحيب لطيفة\n"
            "💍 .زواج [الاسم] — إعلان زواج مرح بالاسم المكتوب\n"
            "🚪 .طرد — مزحة طرد افتراضية داخل المحادثة فقط\n"
            "🌌 .تخيل [موضوع] — مشهد خيالي قصير\n"
            "👑 .المطور — التعرف على المطور\n\n"
            "اكتب الأمر كما هو، مثلاً: .زواج أحمد"
        )

    if lower in {".ترحيب", ".ترحيبنا"}:
        return "أهلاً وسهلاً بك! 🌟 لقد أضفت إلى المحادثة حضوراً جميلاً 😄💙"

    if lower.startswith(".زواج"):
        name = cleaned[len(".زواج"):].strip()
        if not name:
            return "💍 اكتب اسم الشخص بعد الأمر، مثال: .زواج أحمد"
        if len(name) > 80:
            return "الاسم طويل جداً 😅 جرّب كتابة اسم أقصر."
        return (
            f"💍🎉 إعلان فرحة!\n"
            f"ألف مبروك لـ {name} 😍🌹\n"
            "نتمنى لكما أياماً مليئة بالمودة والفرح والسعادة! 🎊"
        )

    if lower in {".طرد", ".اطرد"}:
        return (
            "🚪😄 تم تفعيل مشهد الطرد الكوميدي!\n"
            "قال البوت: عذراً، انتهت صلاحية جلوسك هنا! أمزح فقط 😂\n"
            "ملاحظة: الأمر مزحة داخل الدردشة فقط، ولا يحذف أو يطرد أي شخص من Facebook."
        )

    if lower.startswith(".تخيل"):
        topic = cleaned[len(".تخيل"):].strip()
        if not topic:
            return "🌌 اكتب موضوعاً بعد الأمر، مثال: .تخيل مدينة فوق السحاب"
        if len(topic) > 250:
            return "الموضوع طويل بعض الشيء 😅 يرجى اختصاره."
        return (
            f"🌠 تخيّل {topic}...\n"
            "عالم مليان ألوان ومفاجآت، والخيال فيه ما عنده حدود! ✨🚀"
        )

    if lower in {".المطور", "المطور"}:
        return "👑 المطور الرئيسي للبوت هو: منتصر الفخم 💙🔥"

    if lower in {"مرحبا", "السلام عليكم", "هلا", "hi", "hello", "ابدأ", "القائمة"}:
        if is_admin:
            return (
                "مرحباً بك المطور منتصر الفخم 👑💙\n"
                "أنا مساعدك SUPER AI BOT 🤖✨\n"
                "جاهز لمساعدتك في تطوير البوت! 🚀\n"
                "اكتب نقطة (.) لعرض قائمة الفعاليات."
            )
        return (
            "أهلاً بك في SUPER AI BOT 🤖💙\n"
            "أرسل نقطة (.) لعرض قائمة الفعاليات والأوامر. ✨"
        )

    if lower in {"مساعدة", "help"}:
        return "لرؤية الأوامر والفعاليات، أرسل نقطة واحدة: . ✨"

    if lower == "فعاليات":
        return events_reply()

    if cleaned.startswith("!add "):
        if is_admin:
            return add_event(cleaned)
        return "عذراً، هذا الأمر مخصص لإدارة البوت."

    answer = ai_reply(cleaned, is_admin=is_admin)
    if answer:
        return answer
    return (
        "وصلني سؤالك 👍🤖\n"
        "خدمة الذكاء الاصطناعي لم تُربط بعد.\n"
        "اكتب نقطة (.) لعرض قائمة الأوامر."
    )

@app.get("/")
def home():
    return jsonify({
        "name": "SUPER AI BOT",
        "status": "running",
        "webhook": "/webhook"
    })

@app.get("/webhook")
def verify_webhook():
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")
    if mode == "subscribe" and token and hmac.compare_digest(token, VERIFY_TOKEN):
        return challenge, 200
    return "Verification failed", 403

@app.post("/webhook")
def receive_webhook():
    raw_body = request.get_data()
    if not valid_meta_signature(raw_body, request.headers.get("X-Hub-Signature-256")):
        return "Invalid signature", 403

    payload = request.get_json(silent=True) or {}
    if payload.get("object") != "page":
        return "Not a page event", 404

    for entry in payload.get("entry", []):
        for event in entry.get("messaging", []):
            sender_id = (event.get("sender") or {}).get("id")
            message = event.get("message") or {}
            text = message.get("text")
            if sender_id and text and not message.get("is_echo"):
                reply = handle_text(sender_id, text)
                send_message(sender_id, reply)

    return "EVENT_RECEIVED", 200

if __name__ == "__main__":
    init_db()
    port = int(os.getenv("PORT", "10000"))
    app.run(host="0.0.0.0", port=port)
