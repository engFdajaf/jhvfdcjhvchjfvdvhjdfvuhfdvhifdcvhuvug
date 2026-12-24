import unittest

import replies_system as rs


class NormalizeTests(unittest.TestCase):
    def test_arabic_variants_fold_together(self):
        self.assertEqual(rs.normalize_text("أهلاً"), rs.normalize_text("اهلا"))
        self.assertEqual(rs.normalize_text("رسالة"), rs.normalize_text("رساله"))

    def test_diacritics_and_tatweel_removed(self):
        self.assertEqual(rs.normalize_text("أَهْلاــ"), "اهلا")

    def test_split_keywords_arabic_and_latin_separators(self):
        self.assertEqual(rs.split_keywords("ك1، ك2, k3 | k4"), ["ك1", "ك2", "k3", "k4"])


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.store = {}

    def test_add_and_match_general(self):
        self.assertEqual(rs.add_entry(self.store, -100, "general", ["اهلا"], "اهلا بيك", 1), "added")
        kind, entry = rs.match_reply(self.store, -100, "اهلا")
        self.assertEqual(kind, "general")
        self.assertEqual(entry["text"], "اهلا بيك")

    def test_duplicate_keyword_rejected(self):
        rs.add_entry(self.store, -100, "general", ["اهلا"], "نص", 1)
        self.assertEqual(rs.add_entry(self.store, -100, "general", ["اهلا"], "نص2", 1), "exists")

    def test_whole_word_matching_not_substring(self):
        rs.add_entry(self.store, -100, "general", ["شيت"], "رد", 1)
        self.assertIsNone(rs.match_reply(self.store, -100, "شيرت"))

    def test_multi_keyword_entry(self):
        rs.add_entry(self.store, -100, "multi", ["ك1", "ك2"], "رد متعدد", 1)
        self.assertIsNotNone(rs.match_reply(self.store, -100, "ك2"))
        self.assertIsNotNone(rs.match_reply(self.store, -100, "ك1"))
        self.assertIsNone(rs.match_reply(self.store, -100, "ك3"))

    def test_member_replies_scoped_and_clearable(self):
        rs.add_entry(self.store, -100, "member", ["hello"], "من احمد", 10)
        rs.add_entry(self.store, -100, "member", ["hello"], "من سارة", 20)
        self.assertEqual(len(rs.list_kind(self.store, -100, "member", by=10)), 1)
        self.assertEqual(rs.clear_kind(self.store, -100, "member", by=10), 1)
        self.assertIsNotNone(rs.match_reply(self.store, -100, "hello"))
        self.assertEqual(rs.clear_kind(self.store, -100, "member", by=20), 1)
        self.assertIsNone(rs.match_reply(self.store, -100, "hello"))

    def test_priority_dev_over_general(self):
        rs.add_entry(self.store, -100, "general", ["كلمه"], "عام", 1)
        rs.add_entry(self.store, -100, "dev", ["كلمه"], "مطور", 2)
        kind, entry = rs.match_reply(self.store, -100, "كلمه")
        self.assertEqual(kind, "dev")
        self.assertEqual(entry["text"], "مطور")

    def test_manager_replies_have_priority_and_toggle(self):
        rs.add_entry(self.store, -100, "general", ["كلمه"], "عام", 1)
        rs.add_entry(self.store, -100, "manager", ["كلمه"], "مدير", 2)
        kind, entry = rs.match_reply(self.store, -100, "كلمه")
        self.assertEqual(kind, "manager")
        self.assertEqual(entry["text"], "مدير")
        rs.set_enabled(self.store, -100, "manager_enabled", False)
        kind, entry = rs.match_reply(self.store, -100, "كلمه")
        self.assertEqual(kind, "general")
        self.assertEqual(len(rs.list_kind(self.store, -100, "manager")), 1)
        self.assertEqual(rs.clear_kind(self.store, -100, "manager"), 1)

    def test_legacy_chat_gets_manager_defaults(self):
        self.store[str(-100)] = {
            "enabled": True,
            "general": {},
            "multi": {},
            "member": {},
            "dev": {},
        }
        self.assertEqual(rs.add_entry(self.store, -100, "manager", ["ك"], "رد", 1), "added")
        self.assertTrue(self.store[str(-100)]["manager_enabled"])

    def test_toggles_disable_kinds(self):
        rs.add_entry(self.store, -100, "general", ["كلمه"], "عام", 1)
        rs.add_entry(self.store, -100, "member", ["كلمه"], "عضو", 5)
        rs.set_enabled(self.store, -100, "enabled", False)
        kind, _entry = rs.match_reply(self.store, -100, "كلمه")
        self.assertEqual(kind, "member")
        rs.set_enabled(self.store, -100, "member_enabled", False)
        self.assertIsNone(rs.match_reply(self.store, -100, "كلمه"))

    def test_delete_and_clear(self):
        rs.add_entry(self.store, -100, "general", ["ك1"], "ن1", 1)
        rs.add_entry(self.store, -100, "general", ["ك2"], "ن2", 1)
        self.assertTrue(rs.delete_entry(self.store, -100, "general", "ك1"))
        self.assertFalse(rs.delete_entry(self.store, -100, "general", "ك1"))
        self.assertEqual(rs.clear_kind(self.store, -100, "general"), 1)

    def test_chats_are_isolated(self):
        rs.add_entry(self.store, -100, "general", ["كلمه"], "جروب1", 1)
        self.assertIsNone(rs.match_reply(self.store, -200, "كلمه"))

    def test_invalid_input(self):
        self.assertEqual(rs.add_entry(self.store, -100, "general", [], "نص", 1), "invalid")
        self.assertEqual(rs.add_entry(self.store, -100, "general", ["ك"], "", 1), "invalid")
        self.assertEqual(rs.add_entry(self.store, -100, "unknown", ["ك"], "نص", 1), "invalid")


class HelpTextTests(unittest.TestCase):
    def test_help_contains_sections_and_symbols(self):
        text = rs.extended_help_text()
        self.assertIn("✦ قائمة الأوامر الموسعة ✦", text)
        self.assertIn("❨ اوامر الردود ❩", text)
        self.assertIn("⌯ اضف رد", text)
        self.assertIn("اطردني", text)

    def test_format_entries_limits_and_marks(self):
        entries = [(["ك"], "نص", 1)] * 40
        text = rs.format_entries("الردود", entries, limit=30)
        self.assertIn("⌯", text)
        self.assertIn("10", text)


if __name__ == "__main__":
    unittest.main()
