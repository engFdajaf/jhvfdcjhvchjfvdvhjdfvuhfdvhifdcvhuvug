import unittest
from datetime import datetime, timezone

import suite_extras as extras


class CatalogTests(unittest.TestCase):
    def test_catalog_uses_requested_markers_and_sections(self):
        text = extras.suite_help_text()
        self.assertIn("✦ قائمة الأوامر ✦", text)
        self.assertIn("❨ اوامر السوبر ❩", text)
        self.assertIn("⌯ فحص @username ↢", text)
        self.assertIn("Google AI", text)
        self.assertIn("مزود فيديو", text)

    def test_maintenance_catalog(self):
        self.assertIn("اوامر الصيانة", extras.maintenance_help_text())

    def test_entertainment_catalog_only_lists_existing_games(self):
        text = extras.entertainment_help_text()
        self.assertIn("اوامر التسليه", text)
        self.assertIn("اعلام", text)
        self.assertIn("حظ", text)
        self.assertIn("استثمار", text)
        self.assertNotIn("توليد الفيديو", text)


class ClockTests(unittest.TestCase):
    def test_parse_clock(self):
        self.assertEqual(extras.parse_clock("7:05"), "07:05")
        self.assertEqual(extras.parse_clock("23:59"), "23:59")
        self.assertIsNone(extras.parse_clock("24:00"))
        self.assertIsNone(extras.parse_clock("12:60"))

    def test_night_interval_and_overnight(self):
        evening = datetime(2026, 12, 23, 23, 0, tzinfo=timezone.utc)
        morning = datetime(2026, 12, 24, 5, 0, tzinfo=timezone.utc)
        noon = datetime(2026, 12, 24, 12, 0, tzinfo=timezone.utc)
        self.assertTrue(extras.night_active("22:00", "06:00", evening))
        self.assertTrue(extras.night_active("22:00", "06:00", morning))
        self.assertFalse(extras.night_active("22:00", "06:00", noon))
        self.assertFalse(extras.night_active("22:00", "22:00", evening))


class CreationTests(unittest.TestCase):
    def test_local_creation_prompts(self):
        prompt = extras.creative_prompt("شعر", "  الصداقة   ")
        self.assertIsNotNone(prompt)
        self.assertIn("الصداقة", prompt[1])
        self.assertIsNone(extras.creative_prompt("صوره", "قطة"))
        self.assertIsNone(extras.creative_prompt("شعر", ""))

    def test_content_kind_aliases(self):
        self.assertEqual(extras.content_kind("الروابط"), "link")
        self.assertEqual(extras.content_kind("المعرفات"), "usernames")
        self.assertIsNone(extras.content_kind("غير معروف"))


class PointsCommandTests(unittest.TestCase):
    def test_target_and_amount(self):
        self.assertEqual(
            extras.parse_points_command("اضف نقاط @user 125"),
            ("اضف", "@user", 125),
        )
        self.assertEqual(
            extras.parse_points_command("حذف نقاط ٥٠ بالرد"),
            ("حذف", None, 50),
        )
        self.assertEqual(
            extras.parse_points_command("اضف نقاط بالرد 10 نقطة"),
            ("اضف", None, 10),
        )

    def test_invalid_amount_or_missing_target(self):
        self.assertIsNone(extras.parse_points_command("اضف نقاط @user 0"))
        self.assertIsNone(extras.parse_points_command("اضف نقاط 100"))
        self.assertIsNone(extras.parse_points_command("اضف نقاط @user"))


class BanAndRestrictionFormattingTests(unittest.TestCase):
    def test_ban_list_contains_text_and_names(self):
        text = extras.format_ban_list(["كلمة"], ["اسم"])
        self.assertIn("كلمة", text)
        self.assertIn("اسم", text)
        self.assertIn("النصوص الممنوعة", text)
        self.assertIn("الأسماء الممنوعة", text)

    def test_restriction_report_is_read_only(self):
        text = extras.format_restriction_report([
            {"id": 10, "name": "عضو", "kind": "ban"},
            {"id": 20, "name": "آخر", "kind": "mute"},
        ])
        self.assertIn("محظور", text)
        self.assertIn("مكتوم", text)
        self.assertIn("لا ينفذ أي إجراء", text)
        self.assertIn("لا توجد قيود", extras.format_restriction_report([]))


class CommandOrderTests(unittest.TestCase):
    def test_move_and_sort_preserve_entries(self):
        bucket = {"ب": {"value": "2"}, "ا": {"value": "1"}, "ج": {"value": "3"}}
        self.assertTrue(extras.move_command(bucket, "ج", 1))
        self.assertEqual(list(bucket), ["ج", "ب", "ا"])
        self.assertFalse(extras.move_command(bucket, "ج", 9))
        self.assertTrue(extras.sort_commands(bucket))
        self.assertEqual(list(bucket), ["ا", "ب", "ج"])
        self.assertEqual(bucket["ا"]["value"], "1")


class GroupSettingsHelperTests(unittest.TestCase):
    def test_group_link_normalization(self):
        self.assertEqual(
            extras.normalize_group_link("@TestUser"),
            "https://t.me/TestUser",
        )
        self.assertEqual(
            extras.normalize_group_link("t.me/joinchat/abc"),
            "https://t.me/joinchat/abc",
        )
        self.assertEqual(
            extras.normalize_group_link("https://t.me/+invite"),
            "https://t.me/+invite",
        )
        self.assertIsNone(extras.normalize_group_link("javascript:alert(1)"))
        self.assertIsNone(extras.normalize_group_link("https://t.me/"))
        self.assertIsNone(extras.normalize_group_link("@ab"))
        self.assertIsNone(extras.normalize_group_link("https://t.me/a b"))
        self.assertIsNone(extras.normalize_group_link("https://[::1"))

    def test_rules_payload_and_formatting(self):
        self.assertEqual(
            extras.parse_rules_payload(" الأولى \r\nالثانية|ثالثة "),
            ["الأولى", "الثانية", "ثالثة"],
        )
        self.assertIsNone(extras.parse_rules_payload(""))
        self.assertIsNone(extras.parse_rules_payload("x" * 301))
        self.assertIsNone(extras.parse_rules_payload("|".join(["x"] * 21)))
        formatted = extras.format_rules(["قانون", "<b>ثاني</b>"])
        self.assertIn("• قانون", formatted)
        self.assertIn("<b>ثاني</b>", formatted)
        self.assertEqual(
            extras.format_rules([]),
            "لا توجد قوانين مضافة حاليًا.",
        )

    def test_required_channels_are_filtered_and_bounded(self):
        text = extras.format_required_channels([
            {"chat": "@one", "name": "قناة", "link": "https://t.me/one"},
            {"name": "بدون معرف"},
        ])
        self.assertIn("قناة", text)
        self.assertIn("https://t.me/one", text)
        self.assertNotIn("بدون معرف", text)
        self.assertIn(
            "لا توجد قنوات اشتراك",
            extras.format_required_channels([]),
        )

    def test_music_status_contains_only_safe_flags(self):
        text = extras.format_music_settings(True, False, 2, True)
        self.assertIn("YouTube: مفعّل", text)
        self.assertIn("المشغل: غير متصل", text)
        self.assertIn("الحسابات المساعدة: 2", text)
        self.assertIn("بيانات Telegram API: مكتملة", text)
        self.assertNotIn("hash", text.lower())

    def test_owner_display_name_is_bounded_and_nonempty(self):
        self.assertEqual(extras.normalize_owner_display_name("  المالك   الرئيسي  "), "المالك الرئيسي")
        self.assertIsNone(extras.normalize_owner_display_name(""))
        self.assertIsNone(extras.normalize_owner_display_name("x" * 61))
        self.assertIsNone(extras.normalize_owner_display_name("bad\x00name"))


if __name__ == "__main__":
    unittest.main()
