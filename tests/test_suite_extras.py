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


if __name__ == "__main__":
    unittest.main()
