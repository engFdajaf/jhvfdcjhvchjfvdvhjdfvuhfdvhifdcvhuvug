import unittest
from datetime import datetime, timezone

import advanced_systems as advanced


class RankTests(unittest.TestCase):
    def setUp(self):
        self.ranks = {}

    def test_rank_aliases_and_hierarchy(self):
        self.assertEqual(advanced.normalize_rank("مشرف"), "ادمن")
        self.assertEqual(advanced.normalize_rank("مطور ثانوي"), "مطور ثانوي")
        self.assertGreater(advanced.rank_level("مطور اساسي"), advanced.rank_level("مدير"))

    def test_set_get_clear_rank(self):
        self.assertEqual(advanced.set_rank(self.ranks, -100, 7, "مميز"), "عضو")
        self.assertEqual(advanced.get_rank(self.ranks, -100, 7), "مميز")
        self.assertTrue(advanced.clear_rank(self.ranks, -100, 7))
        self.assertEqual(advanced.get_rank(self.ranks, -100, 7), "عضو")
        self.assertFalse(advanced.clear_rank(self.ranks, -100, 7))

    def test_rank_groups_and_clear_group(self):
        advanced.set_rank(self.ranks, -100, 1, "مطور")
        advanced.set_rank(self.ranks, -100, 2, "مطور ثانوي")
        advanced.set_rank(self.ranks, -100, 3, "مميز")
        self.assertEqual(len(advanced.ranks_by_group(self.ranks, -100, "المطورين")), 2)
        self.assertEqual(advanced.clear_rank_group(self.ranks, -100, "المطورين"), 2)
        self.assertEqual(advanced.get_rank(self.ranks, -100, 3), "مميز")

    def test_rank_command_supports_reply_and_id_forms(self):
        self.assertEqual(advanced.parse_rank_command("رفع مميز بالرد"), ("رفع", "مميز", None))
        self.assertEqual(advanced.parse_rank_command("تنزيل 123 مطور"), ("تنزيل", "مطور", "123"))
        self.assertEqual(advanced.parse_rank_command("رفع @user مدير"), ("رفع", "مدير", "@user"))
        self.assertIsNone(advanced.parse_rank_command("مسح 20"))

    def test_command_normalization_preserves_ta_marbuta(self):
        self.assertEqual(advanced.normalize_command("اوامر متقدمة"), "اوامر متقدمة")
        self.assertEqual(advanced.normalize_command("النبذات الممنوعة"), "النبذات الممنوعة")
        self.assertEqual(advanced.normalize_text("النبذات الممنوعة"), "النبذات الممنوعه")


class TagTests(unittest.TestCase):
    def setUp(self):
        self.tags = {}

    def test_add_find_delete_tag(self):
        self.assertEqual(advanced.add_tag(self.tags, -100, "اهلا بيكم", 9), "added")
        self.assertEqual(advanced.add_tag(self.tags, -100, "اهلا بيكم", 9), "exists")
        self.assertEqual(advanced.find_tag(self.tags, -100, "اهلا بيكم")["by"], 9)
        self.assertTrue(advanced.delete_tag(self.tags, -100, "اهلا بيكم"))
        self.assertIsNone(advanced.find_tag(self.tags, -100, "اهلا بيكم"))

    def test_tag_validation_and_clear(self):
        self.assertEqual(advanced.add_tag(self.tags, -100, "", 1), "invalid")
        advanced.add_tag(self.tags, -100, "واحد", 1)
        advanced.add_tag(self.tags, -100, "اثنين", 1)
        self.assertEqual(len(advanced.list_tags(self.tags, -100)), 2)
        self.assertTrue(advanced.clear_tags(self.tags, -100))
        self.assertEqual(advanced.list_tags(self.tags, -100), [])


class TrendTests(unittest.TestCase):
    def setUp(self):
        self.trends = {}
        self.day = datetime(2026, 12, 23, 12, tzinfo=timezone.utc)

    def test_daily_leaderboard_and_totals(self):
        advanced.record_trend(self.trends, -100, 1, "احمد", at=self.day)
        advanced.record_trend(self.trends, -100, 1, "احمد", at=self.day)
        advanced.record_trend(self.trends, -100, 2, "سارة", at=self.day)
        board = advanced.trend_leaderboard(self.trends, -100, day="2026-12-23")
        self.assertEqual(board[0][0], 1)
        self.assertEqual(board[0][1]["count"], 2)
        self.assertEqual(advanced.trend_totals(self.trends, -100)["messages"], 3)
        self.assertEqual(advanced.user_message_count(self.trends, 2), 1)

    def test_new_day_resets_leaderboard(self):
        advanced.record_trend(self.trends, -100, 1, "احمد", at=self.day)
        later = datetime(2026, 12, 24, 1, tzinfo=timezone.utc)
        advanced.record_trend(self.trends, -100, 2, "سارة", at=later)
        self.assertEqual(advanced.trend_totals(self.trends, -100, day="2026-12-23")["messages"], 0)
        self.assertEqual(advanced.trend_totals(self.trends, -100)["members"], 1)

    def test_reset_trend(self):
        advanced.record_trend(self.trends, -100, 1, "احمد", at=self.day)
        self.assertTrue(advanced.reset_trend(self.trends, -100))
        self.assertEqual(advanced.trend_totals(self.trends, -100)["messages"], 0)


class ProfileTests(unittest.TestCase):
    def test_profile_command_and_text(self):
        self.assertEqual(advanced.parse_profile_command("ايدي"), "id")
        self.assertEqual(advanced.parse_profile_command("منو ضافني"), "inviter")
        user = type("User", (), {"id": 42, "full_name": "احمد", "username": "ahmed"})()
        text = advanced.build_profile_text(user, "مميز", stats=4, joined="2026-01-01")
        self.assertIn("42", text)
        self.assertIn("مميز", text)
        self.assertIn("4", text)


if __name__ == "__main__":
    unittest.main()
