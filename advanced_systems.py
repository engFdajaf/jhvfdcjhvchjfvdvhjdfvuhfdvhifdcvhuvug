"""Pure logic for ranks, saved tags, trends and member profiles.

Telegram integration lives in bot-26.py. This module has no Telegram or
network imports so its rules can be tested independently.
"""

from __future__ import annotations

from datetime import datetime, timezone
import re
import unicodedata


RANK_DEFINITIONS = (
    ("عضو", 0),
    ("مميز", 1),
    ("ادمن", 2),
    ("مدير", 3),
    ("منشئ", 4),
    ("منشئ اساسي", 5),
    ("مالك", 6),
    ("مطور", 7),
    ("مطور ثانوي", 8),
    ("مطور اساسي", 9),
)
RANK_LEVELS = {name: level for name, level in RANK_DEFINITIONS}
RANK_ALIASES = {
    "عضو": "عضو",
    "مميز": "مميز",
    "ادمن": "ادمن",
    "مشرف": "ادمن",
    "مدير": "مدير",
    "منشئ": "منشئ",
    "منشئ اساسي": "منشئ اساسي",
    "مالك": "مالك",
    "مطور": "مطور",
    "مطور ثانوي": "مطور ثانوي",
    "مطور اساسي": "مطور اساسي",
}
RANK_GROUPS = {
    "الاساسيين": {"منشئ اساسي", "مالك", "مطور", "مطور ثانوي", "مطور اساسي"},
    "الثانويين": {"مطور ثانوي"},
    "المطورين": {"مطور", "مطور ثانوي", "مطور اساسي"},
    "المالكين": {"مالك", "مطور", "مطور ثانوي", "مطور اساسي"},
    "المنشئين الاساسيين": {"منشئ اساسي"},
    "المنشئين": {"منشئ", "منشئ اساسي"},
    "المدراء": {"مدير"},
    "الادمنيه": {"ادمن"},
    "المميزين": {"مميز"},
}


def normalize_text(value):
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    text = text.translate(str.maketrans({
        "أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي",
    }))
    text = re.sub(r"[ًٌٍَُِّْـ]", "", text)
    return " ".join(text.split())


def normalize_command(value):
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    text = text.translate(str.maketrans({
        "أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ؤ": "و", "ئ": "ي",
    }))
    text = re.sub(r"[ًٌٍَُِّْـ]", "", text)
    return " ".join(text.split())


def normalize_rank(value):
    normalized = normalize_text(value).lstrip("/@").strip()
    for alias, canonical in RANK_ALIASES.items():
        if normalize_text(alias) == normalized:
            return canonical
    return None


def rank_level(value):
    rank = normalize_rank(value)
    return RANK_LEVELS.get(rank, 0) if rank else 0


def rank_name(value):
    return normalize_rank(value) or "عضو"


def rank_options():
    return tuple(name for name, level in RANK_DEFINITIONS if level > 0)


def normalize_rank_group(value):
    normalized = normalize_text(value)
    for group in RANK_GROUPS:
        if normalize_text(group) == normalized:
            return group
    return normalize_rank(value)


def set_rank(ranks, chat_id, user_id, rank):
    chat_key = str(int(chat_id))
    user_key = str(int(user_id))
    bucket = ranks.setdefault(chat_key, {})
    previous = rank_name(bucket.get(user_key, "عضو"))
    canonical = normalize_rank(rank) or "عضو"
    if canonical == "عضو":
        bucket.pop(user_key, None)
        if not bucket:
            ranks.pop(chat_key, None)
    else:
        bucket[user_key] = canonical
    return previous


def get_rank(ranks, chat_id, user_id):
    bucket = ranks.get(str(int(chat_id)), {}) or {}
    return rank_name(bucket.get(str(int(user_id)), "عضو"))


def clear_rank(ranks, chat_id, user_id):
    chat_key = str(int(chat_id))
    user_key = str(int(user_id))
    bucket = ranks.get(chat_key) or {}
    if user_key not in bucket:
        return False
    bucket.pop(user_key, None)
    if not bucket:
        ranks.pop(chat_key, None)
    return True


def clear_rank_group(ranks, chat_id, group):
    chat_key = str(int(chat_id))
    bucket = ranks.get(chat_key) or {}
    canonical_group = normalize_rank_group(group)
    accepted = RANK_GROUPS.get(canonical_group)
    if accepted is None:
        accepted = {canonical_group} if canonical_group else set()
    removed = 0
    for user_key in list(bucket):
        if bucket[user_key] in accepted:
            bucket.pop(user_key, None)
            removed += 1
    if not bucket:
        ranks.pop(chat_key, None)
    return removed


def ranks_by_group(ranks, chat_id, group):
    bucket = ranks.get(str(int(chat_id)), {}) or {}
    canonical_group = normalize_rank_group(group)
    accepted = RANK_GROUPS.get(canonical_group, {canonical_group})
    return sorted(
        ((int(user_id), rank) for user_id, rank in bucket.items() if rank in accepted),
        key=lambda item: (-rank_level(item[1]), item[0]),
    )


def add_tag(tags, chat_id, text, by):
    text = " ".join(str(text or "").strip().split())
    if not text or len(text) > 500:
        return "invalid"
    chat_key = str(int(chat_id))
    bucket = tags.setdefault(chat_key, [])
    normalized = normalize_text(text)
    if any(normalize_text(item.get("text", "")) == normalized for item in bucket):
        return "exists"
    bucket.append({
        "text": text,
        "by": int(by or 0),
        "created": datetime.now(timezone.utc).isoformat(),
    })
    return "added"


def delete_tag(tags, chat_id, text):
    chat_key = str(int(chat_id))
    bucket = tags.get(chat_key) or []
    normalized = normalize_text(text)
    for index, item in enumerate(bucket):
        if normalize_text(item.get("text", "")) == normalized:
            bucket.pop(index)
            if not bucket:
                tags.pop(chat_key, None)
            return True
    return False


def clear_tags(tags, chat_id):
    return bool(tags.pop(str(int(chat_id)), None))


def list_tags(tags, chat_id, limit=50):
    return list((tags.get(str(int(chat_id)), []) or [])[:limit])


def find_tag(tags, chat_id, text):
    normalized = normalize_text(text)
    for item in tags.get(str(int(chat_id)), []) or []:
        if normalize_text(item.get("text", "")) == normalized:
            return item
    return None


def record_trend(trends, chat_id, user_id, name, at=None, increment=1):
    at = at or datetime.now(timezone.utc)
    day = at.date().isoformat()
    chat_key = str(int(chat_id))
    user_key = str(int(user_id))
    chat = trends.setdefault(chat_key, {"day": day, "users": {}})
    if chat.get("day") != day:
        chat["day"] = day
        chat["users"] = {}
    users = chat.setdefault("users", {})
    record = users.setdefault(user_key, {"name": str(name or "مستخدم"), "count": 0, "last": 0.0})
    record["name"] = str(name or record.get("name") or "مستخدم")[:100]
    record["count"] = max(0, int(record.get("count", 0)) + int(increment))
    record["last"] = float(at.timestamp())
    if len(users) > 500:
        for stale_key in sorted(users, key=lambda key: users[key].get("last", 0))[:-500]:
            users.pop(stale_key, None)
    return record


def trend_leaderboard(trends, chat_id, day=None, limit=10):
    chat = trends.get(str(int(chat_id)), {}) or {}
    if day is not None and chat.get("day") != day:
        return []
    users = chat.get("users", {}) or {}
    return sorted(
        ((int(user_id), record) for user_id, record in users.items()),
        key=lambda item: (-int(item[1].get("count", 0)), item[0]),
    )[:limit]


def trend_totals(trends, chat_id, day=None):
    chat = trends.get(str(int(chat_id)), {}) or {}
    if day is not None and chat.get("day") != day:
        return {"messages": 0, "members": 0, "day": day}
    users = chat.get("users", {}) or {}
    return {
        "messages": sum(max(0, int(record.get("count", 0) or 0)) for record in users.values()),
        "members": len(users),
        "day": chat.get("day"),
    }


def user_message_count(trends, user_id, chat_id=None):
    total = 0
    for current_chat, chat in trends.items():
        if chat_id is not None and str(current_chat) != str(int(chat_id)):
            continue
        record = (chat.get("users", {}) or {}).get(str(int(user_id)))
        if record:
            total += max(0, int(record.get("count", 0) or 0))
    return total


def reset_trend(trends, chat_id):
    return bool(trends.pop(str(int(chat_id)), None))


def format_rank_list(title, entries):
    if not entries:
        return f"لا يوجد أحد في {title}."
    lines = [f"✦ {title} ✦"]
    for user_id, rank in entries[:50]:
        lines.append(f"⌯ {user_id} ↢ {rank}")
    if len(entries) > 50:
        lines.append(f"… وعدد الباقي {len(entries) - 50}")
    return "\n".join(lines)


def format_trend(title, leaderboard, totals=None):
    lines = [f"✦ {title} ✦"]
    if totals:
        lines.append(f"الرسائل: {totals.get('messages', 0)} | الأعضاء النشطون: {totals.get('members', 0)}")
    if not leaderboard:
        lines.append("لا توجد بيانات بعد.")
    else:
        for position, (user_id, record) in enumerate(leaderboard, 1):
            lines.append(
                f"{position}. {record.get('name', 'مستخدم')} ↢ "
                f"{record.get('count', 0)} رسالة (ID: {user_id})"
            )
    return "\n".join(lines)


def parse_rank_command(text):
    normalized = normalize_text(text).lstrip("/")
    normalized = re.sub(r"\s+بالرد$", "", normalized)
    normalized = re.sub(r"\s+بالمعرف$", "", normalized)
    match = re.fullmatch(r"(رفع|ارفع|تنزيل|انزل|مسح)\s+(.+)", normalized)
    if not match:
        return None
    action, rest = match.groups()
    rest = rest.strip()
    if action == "مسح" and rest.isdigit():
        return None
    for rank in sorted(RANK_LEVELS, key=lambda item: len(normalize_text(item)), reverse=True):
        normalized_rank = normalize_text(rank)
        if rest == normalized_rank:
            return action, rank, None
        if rest.startswith(normalized_rank + " "):
            return action, rank, rest[len(normalized_rank):].strip()
        if rest.endswith(" " + normalized_rank):
            return action, rank, rest[: -len(normalized_rank) - 1].strip()
    return action, None, rest or None


def parse_tag_command(text):
    normalized = normalize_text(text).lstrip("/")
    patterns = (
        (r"اضف\s+تاك\s+(.+)", "add"),
        (r"(?:حذف|مسح|شيل)\s+تاك\s+(.+)", "delete"),
        (r"(?:التاكات المضافه|التاكات المضافة|تاكاتي)", "list"),
        (r"مسح\s+التاكات\s+المضافه", "clear"),
    )
    for pattern, action in patterns:
        match = re.fullmatch(pattern, normalized)
        if match:
            return action, (match.group(1).strip() if match.lastindex else None)
    return None


def parse_profile_command(text):
    normalized = normalize_text(text).lstrip("/")
    commands = {
        "ايدي": "id", "ايديي": "id", "معرف": "id", "معرفي": "id",
        "معلوماتي": "info", "اسمي": "name", "احصائياتي": "stats",
        "تفاعلي": "stats", "رتبتي": "rank", "منو ضافني": "inviter",
        "انشاء حسابي": "register", "نزلني": "demote",
    }
    return commands.get(normalized)


def build_profile_text(user, rank, stats=None, joined=None):
    user_id = int(getattr(user, "id", 0) or 0)
    name = getattr(user, "full_name", None) or getattr(user, "first_name", None) or "مستخدم"
    username = getattr(user, "username", None)
    lines = [
        "✦ معلوماتي ✦",
        f"الاسم: {name}",
        f"الايدي: {user_id}",
        f"اليوزر: @{username}" if username else "اليوزر: غير مضاف",
        f"رتبتي: {rank}",
    ]
    if joined:
        lines.append(f"تاريخ التسجيل: {joined}")
    if stats is not None:
        lines.append(f"رسائلي: {stats}")
    return "\n".join(lines)


def mention_table(records, batch_size=6):
    records = list(records)
    return [
        " - ".join(str(record) for record in records[start:start + batch_size])
        for start in range(0, len(records), batch_size)
    ]


def advanced_help_text():
    return "\n".join([
        "✦ القائمة المتقدمة ✦",
        "",
        "❨ الرتب المخصصة ❩",
        "⌯ رفع <رتبة> ↢ تعيين رتبة بالرد أو بالمعرف",
        "⌯ تنزيل <رتبة> ↢ إزالة رتبة مطابقة",
        "⌯ ارفعني ↢ رتبة مميز إذا كان إعدادها مفعّلًا",
        "⌯ نزلني ↢ مسح رتبك المخصصة",
        "⌯ رتبتي ↢ عرض رتبك",
        "⌯ المطورين / المالكين / المميزين ↢ قوائم الرتب للمشرفين",
        "⌯ مسح <مجموعة-رتب> ↢ مسح رتبة أو مجموعة رتب",
        "⌯ اشراف ↢ عرض مشرفي تيليجرام",
        "",
        "❨ السوبر ❩",
        "⌯ تفعيل السوبر / تعطيل السوبر ↢ للمالك فقط",
        "⌯ فحص @username ↢ بيانات عامة مع صلاحية",
        "⌯ اعدادات السوبر ↢ حالة السوبر ورفع مميز",
        "",
        "❨ التاكات ❩",
        "⌯ اضف تاك <نص> ↢ حفظ تاك للمشرفين",
        "⌯ حذف تاك <نص> ↢ حذف تاك محفوظ",
        "⌯ التاكات المضافة ↢ عرض التاكات",
        "⌯ تاك للمشرفين ↢ منشن المشرفين",
        "⌯ تاك + عدد ↢ منشن عدد من الأعضاء مؤخرين",
        "⌯ تاك للكل ↢ منشن كل الأعضاء المعروفين",
        "⌯ تفعيل all / تعطيل all ↢ تشغيل أو إيقاف التاك",
        "",
        "❨ الترند ❩",
        "⌯ ترند / ترند اليوم ↢ أعلى الأعضاء برسائل اليوم",
        "⌯ التفاعل ↢ رسائل ونشطون اليوم",
        "⌯ تصفير الترند ↢ للمشرفين",
        "⌯ تفعيل ترند / تعطيل ترند ↢ إعداد التسجيل",
        "",
        "❨ العضو والايدي ❩",
        "⌯ ايدي / معلوماتي / اسمي ↢ ملفك الشخصي",
        "⌯ احصائياتي / تفاعلي / رتبتي ↢ إحصاءاتك ورتبتك",
        "⌯ منو ضافني ↢ معرف الداعي إن كان مسجلًا",
        "⌯ انشاء حسابي ↢ تسجيل حسابك",
        "⌯ تفعيل الايدي بالصوره / تعطيلها ↢ إعداد ظهور الايدي",
        "⌯ اعدادات الايدي ↢ إعدادات العرض",
        "",
        "معرف تيليجرام الحقيقي ثابت ولا يمكن تغييره. الرتب المخصصة لا تمنح صلاحيات تيليجرام.",
    ])
