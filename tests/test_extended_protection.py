import unittest

from extended_protection import contains_invite_link, has_hashtags, has_persian


class InviteLinkTests(unittest.TestCase):
    def test_joinchat_and_plus_links(self):
        self.assertTrue(contains_invite_link("ادخل t.me/joinchat/AbCd1234"))
        self.assertTrue(contains_invite_link("https://t.me/+AbCd1234"))
        self.assertTrue(contains_invite_link("telegram.me/joinchat/XYZ"))

    def test_regular_links_are_not_invites(self):
        self.assertFalse(contains_invite_link("شوف t.me/username"))
        self.assertFalse(contains_invite_link("https://example.com"))
        self.assertFalse(contains_invite_link(""))


class HashtagTests(unittest.TestCase):
    def test_hashtags_detected(self):
        self.assertTrue(has_hashtags("كلام #ترند"))
        self.assertTrue(has_hashtags("#test"))

    def test_no_hashtag(self):
        self.assertFalse(has_hashtags("كلام عادي"))
        self.assertFalse(has_hashtags(""))


class PersianTests(unittest.TestCase):
    def test_persian_letters_detected(self):
        for word in ("پروانه", "چطور", "ژاله", "گل", "ایران", "کتاب"):
            with self.subTest(word=word):
                self.assertTrue(has_persian(word))

    def test_arabic_text_not_flagged(self):
        self.assertFalse(has_persian("مرحبا بكم في المجموعة"))
        self.assertFalse(has_persian(""))


if __name__ == "__main__":
    unittest.main()
