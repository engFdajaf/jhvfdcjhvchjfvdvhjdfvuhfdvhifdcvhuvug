"""Arabic command catalog and small pure helpers for the extended suite."""

from __future__ import annotations

from datetime import datetime, timezone
import re
import unicodedata

import advanced_systems as advanced


def _section(title, rows):
    return "\n".join(
        [f"❨ {title} ❩"]
        + [f"⌯ {command} ↢ {description}" for command, description in rows]
    )


def suite_help_text():
    sections = [
        _section("اوامر السوبر", [
            ("تفعيل السوبر / تعطيل السوبر", "للمالك فقط"),
            ("فحص @username", "بيانات عامة بصلاحية"),
            ("رفع <رتبة> بالرد أو بالمعرف", "رتبة بوت مخصصة"),
            ("منع <نص> بالنبذه", "إضافة كلمة ممنوعة من رسالة"),
            ("منع <اسم> بالاسم", "إضافة اسم ممنوع"),
            ("مسح النبذات الممنوعه / مسح الاسماء الممنوعه", "تصفير القائمة"),
            ("تكرار بالرد / اضف كلمة تكرار <كلمة>", "حماية التكرار وقائمته"),
            ("كلمات التكرار / مسح كلمات التكرار", "عرض أو تصفير قائمة التكرار"),
            ("قائمة المنع / مسح قائمة المنع", "عرض أو تصفير النصوص والأسماء معًا"),
        ]),
        _section("اوامر التاكات", [
            ("اضف تاك <نص> / حذف تاك <نص>", "إدارة التاك المحفوظ"),
            ("التاكات المضافة", "عرض التاكات"),
            ("تاك للمشرفين / تاك + عدد / تاك للكل", "منشن الأعضاء"),
            ("تفعيل all / تعطيل all", "تشغيل أو إيقاف التاك"),
            ("تفعيل/تعطيل اضف تاك", "تفعيل أو إيقاف إضافة التاك"),
        ]),
        _section("اوامر الردود", [
            ("اضف رد Keyword | نص الرد", "إضافة رد عام"),
            ("اضف رد متعدد ك1، ك2 | النص", "إضافة رد متعدد"),
            ("اضف ردي Keyword | نص الرد", "إضافة رد للعضو"),
            ("الردود / الردود المتعدده / مسح ردي", "عرض أو مسح الردود"),
            ("اضف رد مدير Keyword | النص / ردود المدير", "إدارة ردود المشرفين"),
            ("تفعيل/تعطيل ردود المدير / اعدادات رد", "إعدادات الردود"),
            ("تفعيل/تعطيل ردود البوت", "تشغيل الردود السريعة"),
        ]),
        _section("ادارة البوت بالمجموعة", [
            ("اوامر / ادارة البوت", "القائمة الموجودة بالإجراءات"),
            ("الاعدادات", "إعدادات المجموعة"),
            ("اضف امر <اسم> | <نص> / حذف امر <اسم>", "أوامر ثابتة خاصة بالجروب"),
            ("تفعيل/تعطيل امر <اسم> / الاوامر المضافه", "إدارة الأوامر المضافة"),
            ("مسح الاوامر المضافه", "تصفير أوامر الجروب"),
            ("ترتيب الاوامر / تحريك امر <اسم> <رقم>", "ترتيب الأوامر المضافة"),
            ("اضف نقاط <عضو> <عدد> / حذف نقاط <عضو> <عدد>", "إدارة رصيد Mo Coin للمشرفين"),
            ("المالك", "معرف المالك وإعداداته الآمنة"),
        ]),
        _section("ادارة الانذارات", [
            ("انذار <سبب> بالرد", "إضافة إنذار"),
            ("انذاراتي", "عرض إنذاراتك"),
            ("مسح انذار بالرد / مسح الانذارات بالرد", "للمشرفين"),
            ("تفعيل/تعطيل الانذار", "تشغيل نظام الإنذار"),
        ]),
        _section("التعطيلات والتفعيل", [
            ("قفل <نوع> / فتح <نوع>", "تفعيل فلاتر الحماية"),
            ("تفعيل/تعطيل <الترحيب، الردود، الايدي...>", "إعدادات الميزات"),
        ]),
        _section("ضبط المالك", [
            ("المالك / اعدادات المالك", "عرض المالك بدون نقل صلاحيات"),
            ("تعيين المالك", "يُضبط بأمان من متغير بيئة البوت"),
        ]),
        _section("استخدام العضو", [
            ("ايدي / معلوماتي / احصائياتي / رتبتي", "الملف والإحصاءات"),
            ("منو ضافني / انشاء حسابي", "الداعي وتسجيل الحساب"),
            ("شعر <موضوع> / راب <موضوع> / غنيلي <موضوع>", "توليد نص محلي"),
            ("صوره/فلم / ممز", "توليد عبر Google AI بعد إضافة المفتاح"),
            ("ريمكس بالرد على صورة", "تعديل عبر Google AI"),
            ("متحركه / فيديو", "تحتاج مزود فيديو خارجي"),
        ]),
        _section("اوامر التنظيف", [
            ("تنظيف <عدد> / مسح <عدد>", "مسح رسائل حديثة"),
            ("تنظيف الروابط / الميديا / المعرفات", "تنظيف المحتوى المتتبع"),
            ("تفعيل/تعطيل المسح التلقائي", "إعداد المسح التلقائي"),
            ("تفعيل/تعطيل الوضع الليلي", "إعداد الوضع الليلي"),
        ]),
        _section("اوامر الترند والتفاعل", [
            ("ترند / ترند اليوم / التفاعل", "لوحة الرسائل اليوم"),
            ("تصفير الترند / تفعيل ترند / تعطيل ترند", "للمشرفين"),
        ]),
        _section("اوامر الترحيب", [
            ("تفعيل/تعطيل الترحيب", "تشغيل الترحيب"),
            ("وضع ترحيب <نص> / مسح الترحيب / الترحيب", "إدارة نص الترحيب"),
            ("تفعيل/تعطيل الترحيب الثانوي", "رسالة بديلة عند فشل الأساسي"),
        ]),
        _section("ادارة الايدي", [
            ("ايدي / ايديي", "عرض معرفك الحقيقي"),
            ("تفعيل/تعطيل الايدي / تفعيل الايدي بالصوره", "إعداد العرض"),
            ("تغيير الايدي / تعين الايدي / مسح الايدي", "المعرف ثابت ولا يمكن تغييره"),
        ]),
        _section("اوامر المنع", [
            ("منع <نص> بالنبذه / بالاسم", "إضافة منع"),
            ("الغاء منع <نص> بالنبذه / بالاسم", "إزالة منع"),
            ("قائمة المنع / مسح قائمة المنع", "عرض أو تصفير قائمة المنع"),
        ]),
        _section("اوامر التقييد والطرد", [
            ("طرد / حظر / كتم بالرد", "إجراءات المشرفين"),
            ("الغاء حظر / الغاء كتم / رفع القيود", "إلغاء الإجراءات"),
            ("المقيدين / المحظورين / المكتومين", "سجلات الإجراءات"),
            ("كشف القيود", "عرض قيود هذه المجموعة فقط بدون تنفيذ أوامر"),
        ]),
        _section("اوامر خدمية", [
            ("يوت <اسم أو رابط> / فيد <اسم أو رابط>", " YouTube والصوت"),
            ("تفعيل/تعطيل قبول الطلبات", "إعداد طلبات الانضمام"),
            ("اعدادات الطلبات", "عرض وضع الطلبات"),
        ]),
        _section("اوامر الرفع والتنزيل", [
            ("رفع <رتبة> / تنزيل <رتبة>", "رتب البوت المخصصة"),
            ("ارفعني / نزلني / رتبتي", "إدارة رتبك"),
            ("الاساسيين / المطورين / المالكين / المميزين", "قوائم الرتب"),
        ]),
        _section("اعدادات الطلبات", [
            ("قبول الطلبات تلقائيا / رفض الطلبات تلقائيا", "وضع تلقائي"),
            ("طلبات انضمام يدوي", "مراجعة المشرفين"),
        ]),
    ]
    return "\n\n".join(["✦ قائمة الأوامر ✦"] + sections + [(
        "ملاحظة: الرتب المخصصة لا تمنح صلاحيات تيليجرام، ومعرف تيليجرام الحقيقي ثابت. "
        "توليد الصور عبر Google AI بعد إضافة المفتاح، بينما الفيديو والصور المتحركة يحتاجان مزودًا مخصصًا."
    )])


def maintenance_help_text():
    return "\n\n".join([
        "✦ اوامر الصيانة ✦",
        _section("التنظيف", [
            ("تنظيف <عدد>", "مسح آخر الرسائل المتتبع"),
            ("تفعيل/تعطيل المسح التلقائي", "إعداد المسح"),
            ("تفعيل/تعطيل الوضع الليلي", "إعداد الوضع الليلي"),
            ("اوامر التنظيف", "عرض هذه القائمة"),
        ]),
    ])


def parse_clock(value):
    match = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", str(value or ""))
    if not match:
        return None
    hour, minute = (int(part) for part in match.groups())
    if hour > 23 or minute > 59:
        return None
    return f"{hour:02d}:{minute:02d}"


def night_active(start, end, now=None):
    start = parse_clock(start)
    end = parse_clock(end)
    if not start or not end or start == end:
        return False
    now = now or datetime.now(timezone.utc)
    current = now.hour * 60 + now.minute
    start_minutes = int(start[:2]) * 60 + int(start[3:])
    end_minutes = int(end[:2]) * 60 + int(end[3:])
    if start_minutes < end_minutes:
        return start_minutes <= current < end_minutes
    return current >= start_minutes or current < end_minutes


def creative_prompt(kind, topic):
    kind = advanced.normalize_text(kind)
    topic = " ".join(str(topic or "").split())[:240]
    if kind not in {"شعر", "راب", "غنيلي"} or not topic:
        return None
    instructions = {
        "شعر": "اكتب قصيدة عربية قصيرة وجميلة عن الموضوع، بلا مقدمة أو شرح.",
        "راب": "اكتب كلمات راب عربية قصيرة وإيقاعية عن الموضوع، بلا مقدمة أو شرح.",
        "غنيلي": "اكتب كلمات أغنية عربية قصيرة عن الموضوع، بلا مقدمة أو شرح.",
    }
    return instructions[kind], f"الموضوع: {topic}"


def content_kind(value):
    normalized = advanced.normalize_text(value)
    return {
        "الروابط": "link",
        "الرابط": "link",
        "التعديل": "text",
        "الميديا": "media",
        "الصور": "photo",
        "الفيديو": "video",
        "الصوت": "voice",
        "الملفات": "document",
        "الملصقات": "sticker",
        "المعرفات": "usernames",
    }.get(normalized)


def parse_points_command(raw):
    text = unicodedata.normalize("NFKC", str(raw or "")).strip()
    text = text.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    text = re.sub(r"\s+", " ", text)
    patterns = (
        (re.compile(r"^(اضف|حذف)\s+نقاط\s+(\d{1,9})(?:\s+(?:نقطة|نقاط))?\s+بالرد$", re.IGNORECASE), False),
        (re.compile(r"^(اضف|حذف)\s+نقاط\s+بالرد\s+(\d{1,9})(?:\s+(?:نقطة|نقاط))?$", re.IGNORECASE), False),
        (re.compile(r"^(اضف|حذف)\s+نقاط\s+(.+?)\s+(\d{1,9})(?:\s+(?:نقطة|نقاط))?$", re.IGNORECASE), True),
    )
    for pattern, has_target in patterns:
        match = pattern.fullmatch(text)
        if not match:
            continue
        action = match.group(1)
        if has_target:
            target, amount_raw = match.group(2), match.group(3)
        else:
            target, amount_raw = None, match.group(2)
        amount = int(amount_raw)
        if not 1 <= amount <= 1000000000:
            return None
        target = str(target or "").strip()
        if has_target and not target:
            return None
        return action, target or None, amount
    return None


def format_ban_list(bad_words, banned_names):
    words = [str(item) for item in (bad_words or []) if str(item).strip()]
    names = [str(item) for item in (banned_names or []) if str(item).strip()]
    lines = ["✦ قائمة المنع ✦", "", "❨ النصوص الممنوعة ❩"]
    lines.extend(f"⌯ {item} ↢ ممنوع" for item in words[:100])
    if not words:
        lines.append("لا توجد نصوص ممنوعة.")
    elif len(words) > 100:
        lines.append(f"… وعدد الباقي {len(words) - 100}")
    lines.extend(["", "❨ الأسماء الممنوعة ❩"])
    lines.extend(f"⌯ {item} ↢ ممنوع" for item in names[:100])
    if not names:
        lines.append("لا توجد أسماء ممنوعة.")
    elif len(names) > 100:
        lines.append(f"… وعدد الباقي {len(names) - 100}")
    return "\n".join(lines)


def format_restriction_report(records):
    lines = ["✦ كشف القيود ✦"]
    clean = [record for record in (records or []) if isinstance(record, dict)]
    if not clean:
        lines.append("لا توجد قيود مسجلة في هذه المجموعة.")
        return "\n".join(lines)
    labels = {"ban": "محظور", "mute": "مكتوم"}
    for record in clean[:50]:
        uid = record.get("id", "?")
        name = str(record.get("name") or f"مستخدم {uid}")[:60]
        kind = labels.get(record.get("kind"), "مقيد")
        lines.append(f"⌯ {name} ↢ {kind} — ID: {uid}")
    if len(clean) > 50:
        lines.append(f"… وعدد الباقي {len(clean) - 50}")
    lines.append("العرض مقتصر على هذه المجموعة ولا ينفذ أي إجراء.")
    return "\n".join(lines)


def move_command(bucket, name, position):
    if not isinstance(bucket, dict) or name not in bucket:
        return False
    try:
        position = int(position)
    except (TypeError, ValueError):
        return False
    items = list(bucket.items())
    if position < 1 or position > len(items):
        return False
    index = next(index for index, item in enumerate(items) if item[0] == name)
    item = items.pop(index)
    items.insert(position - 1, item)
    bucket.clear()
    bucket.update(items)
    return True


def sort_commands(bucket):
    if not isinstance(bucket, dict):
        return False
    items = sorted(bucket.items(), key=lambda item: advanced.normalize_text(item[0]))
    bucket.clear()
    bucket.update(items)
    return True
