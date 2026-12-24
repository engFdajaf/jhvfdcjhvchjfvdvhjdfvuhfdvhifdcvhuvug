"""Extended per-chat replies suite: general / member / dev / manager replies with multi-keyword support.

Pure logic only — Telegram wiring lives in bot-26.py. Commands are matched
against text normalized with the same rules as the bot's protection commands.

Storage shape (extended_replies):
{
  str(chat_id): {
    "enabled": bool, "member_enabled": bool, "dev_enabled": bool,
    "manager_enabled": bool,
    "general": {norm_keyword: entry},
    "multi": {norm_keyword: entry},          # entry holds several keywords
    "member": {str(user_id): {norm_keyword: entry}},
    "dev": {norm_keyword: entry},
    "manager": {norm_keyword: entry},
  }
}
entry = {"keywords": [original...], "text": str, "by": int}
"""

import re
import unicodedata

_ARABIC_FOLD = str.maketrans({
    "أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي",
})
_DIACRITICS_RE = re.compile(r"[ًٌٍَُِّْـ]")

KINDS = ("general", "multi", "dev", "manager")


def normalize_text(text):
    value = unicodedata.normalize("NFKC", str(text or "")).lower().translate(_ARABIC_FOLD)
    value = _DIACRITICS_RE.sub("", value)
    return " ".join(value.split())


def split_keywords(raw):
    parts = re.split(r"[،,|~\n]+", str(raw or ""))
    return [part.strip() for part in parts if part.strip()]


def _pattern(keyword):
    norm = normalize_text(keyword)
    if not norm:
        return None
    body = r"\s+".join(re.escape(part) for part in norm.split(" "))
    return re.compile(r"(?<!\w)" + body + r"(?!\w)", re.UNICODE)


def _chat(store, chat_id, create=False):
    key = str(chat_id)
    chat = store.get(key)
    if chat is None and create:
        chat = {
            "enabled": True, "member_enabled": True, "dev_enabled": True,
            "manager_enabled": True,
            "general": {}, "multi": {}, "member": {}, "dev": {}, "manager": {},
        }
        store[key] = chat
    if chat is not None:
        chat.setdefault("enabled", True)
        chat.setdefault("member_enabled", True)
        chat.setdefault("dev_enabled", True)
        chat.setdefault("manager_enabled", True)
        for kind in KINDS:
            chat.setdefault(kind, {})
        chat.setdefault("member", {})
    return chat


def _bucket(chat, kind, by=None, create=False):
    if kind == "member":
        key = str(int(by or 0))
        if key not in chat["member"] and create:
            chat["member"][key] = {}
        return chat["member"].get(key)
    if kind in KINDS:
        return chat[kind]
    return None


def add_entry(store, chat_id, kind, keywords, text, by):
    keywords = [str(k).strip() for k in keywords if str(k).strip()]
    text = str(text or "").strip()
    if not keywords or not text:
        return "invalid"
    chat = _chat(store, chat_id, create=True)
    bucket = _bucket(chat, kind, by=by, create=True)
    if bucket is None:
        return "invalid"
    norm = normalize_text(keywords[0])
    if norm in bucket:
        return "exists"
    bucket[norm] = {"keywords": keywords, "text": text, "by": int(by or 0)}
    return "added"


def delete_entry(store, chat_id, kind, keyword, by=None):
    chat = _chat(store, chat_id)
    if chat is None:
        return False
    bucket = _bucket(chat, kind, by=by)
    if bucket is None:
        return False
    norm = normalize_text(keyword)
    if norm not in bucket:
        return False
    del bucket[norm]
    if kind == "member" and not bucket:
        chat["member"].pop(str(int(by or 0)), None)
    return True


def clear_kind(store, chat_id, kind, by=None):
    chat = _chat(store, chat_id)
    if chat is None:
        return 0
    if kind == "member":
        key = str(int(by or 0))
        removed = len(chat["member"].get(key, {}))
        chat["member"].pop(key, None)
        return removed
    if kind in KINDS:
        removed = len(chat[kind])
        chat[kind] = {}
        return removed
    return 0


def list_kind(store, chat_id, kind, by=None):
    chat = _chat(store, chat_id)
    if chat is None:
        return []
    if kind == "member":
        bucket = _bucket(chat, kind, by=by) or {}
        entries = list(bucket.values())
    elif kind in KINDS:
        entries = list(chat[kind].values())
    else:
        return []
    return [(entry["keywords"], entry["text"], entry["by"]) for entry in entries]


def set_enabled(store, chat_id, field, value):
    if field not in ("enabled", "member_enabled", "dev_enabled", "manager_enabled"):
        raise ValueError(f"unknown toggle field: {field}")
    chat = _chat(store, chat_id, create=True)
    chat[field] = bool(value)


def _bucket_matches(bucket, norm_text):
    for entry in bucket.values():
        for keyword in entry["keywords"]:
            pattern = _pattern(keyword)
            if pattern is not None and pattern.search(norm_text):
                return entry
    return None


def match_reply(store, chat_id, text):
    """Return (kind, entry) for the first hit, or None.

    Priority: dev > manager > general > multi > member. Disabled toggles skip their kind.
    Matching is whole-word/phrase on normalized text.
    """
    chat = _chat(store, chat_id)
    if chat is None:
        return None
    norm_text = normalize_text(text)
    if not norm_text:
        return None
    if chat.get("dev_enabled", True):
        hit = _bucket_matches(chat["dev"], norm_text)
        if hit:
            return "dev", hit
    if chat.get("manager_enabled", True):
        hit = _bucket_matches(chat["manager"], norm_text)
        if hit:
            return "manager", hit
    if chat.get("enabled", True):
        hit = _bucket_matches(chat["general"], norm_text)
        if hit:
            return "general", hit
        hit = _bucket_matches(chat["multi"], norm_text)
        if hit:
            return "multi", hit
    if chat.get("member_enabled", True):
        for bucket in chat["member"].values():
            hit = _bucket_matches(bucket, norm_text)
            if hit:
                return "member", hit
    return None


def format_entries(title, entries, limit=30):
    lines = [f"✦ {title} ✦"]
    for keywords, text, _by in entries[:limit]:
        lines.append(f"⌯ {', '.join(keywords)} ↢ {text[:80]}")
    if len(entries) > limit:
        lines.append(f"… وعدد الباقي {len(entries) - limit}")
    return "\n".join(lines)


def extended_help_text():
    return "\n".join([
        "✦ قائمة الأوامر الموسعة ✦",
        "",
        "❨ اوامر الردود ❩",
        "",
        "⌯ الردود ↢ تشوف كل الردود المضافه",
        "⌯ الردود المتعدده ↢ تشوف كل الردود المتعدده المضافه",
        "⌯ اضف رد ↢ اضف رد — الصيغة: اضف رد الكلمة | نص الرد (أو بالرد على رسالة)",
        "⌯ اضف رد متعدد ↢ اضف رد متعدد ك1، ك2 | نص الرد",
        "⌯ اضف ردي ↢ خاص بالاعضاء — اضف ردي الكلمة | نص الرد",
        "⌯ اضف رد مطور ↢ للمالك فقط",
        "⌯ اضف رد مدير Keyword | نص الرد ↢ رد يديره المشرفون",
        "⌯ ردود المدير / مسح ردود المدير ↢ عرض أو مسح ردود المشرفين",
        "⌯ تفعيل/تعطيل ردود المدير ↢ تشغيل أو إيقاف ردود المدير",
        "⌯ مسح رد ↢ مسح رد بكلمته — مسح رد الكلمة",
        "⌯ مسح رد متعدد ↢ مسح رد متعدد بكلمة من كلماته",
        "⌯ مسح ردي ↢ امسح كل ردودك من ردود الاعضاء",
        "⌯ مسح الردود ↢ امسح كل الردود العامه",
        "⌯ مسح الردود المتعدده ↢ امسح كل الردود المتعدده",
        "⌯ تفعيل/تعطيل الردود ↢ تشغيل أو إيقاف الردود العامه",
        "⌯ تفعيل/تعطيل ردود الاعضاء ↢ تشغيل أو إيقاف ردود الاعضاء",
        "⌯ تفعيل/تعطيل ردود المطور ↢ للمالك فقط",
        "",
        "❨ اوامر القفل والفتح الجديدة ❩",
        "",
        "⌯ قفل ↣ فتح الهشتاق ↢ منع #الهشتاقات",
        "⌯ قفل ↣ فتح الفارسية ↢ منع الكتابة بالحروف الفارسية (پ چ ژ گ)",
        "⌯ قفل ↣ فتح الجهات ↢ منع جهات الاتصال",
        "⌯ قفل ↣ فتح الانلاين ↢ منع رسائل الانلاين",
        "⌯ قفل ↣ فتح الكلام الكثير ↢ منع النصوص الطويلة (500 حرف افتراضيًا)",
        "⌯ قفل ↣ فتح الرابط ↢ منع روابط الدعوات t.me/joinchat",
        "⌯ قفل ↣ فتح التعديل ↢ حذف الرسائل المعدلة",
        "⌯ قفل ↣ فتح الدردشه ↢ قفل كتابة المجموعة (صلاحيات)",
        "⌯ قفل ↣ فتح المتحركات ↢ منع الجيف",
        "⌯ قفل ↣ فتح الكل ↢ تفعيل كل الحمايات دفعة واحدة",
        "",
        "❨ اوامر التفعيل والتعطيل ❩",
        "",
        "⌯ تعطيل الحماية ↢ إيقاف كل الفلاتر (موجود مسبقًا)",
        "⌯ تعطيل الرابط ↢ إيقاف فلتر روابط الدعوات",
        "⌯ تعطيل المنشن ↢ إيقاف فلتر اليوزرات (موجود مسبقًا)",
        "⌯ تعطيل التحقق ↢ إيقاف الكابتشا (موجود مسبقًا)",
        "⌯ تعطيل اطردني ↢ إيقاف أمر اطردني للعضو",
        "",
        "❨ امر العضو ❩",
        "",
        "⌯ اطردني ↢ يطردك من المجموعة (ل لاعضاء فقط)",
        "",
        "لفتح القائمة في أي وقت أرسل: اوامر موسعه",
    ])
