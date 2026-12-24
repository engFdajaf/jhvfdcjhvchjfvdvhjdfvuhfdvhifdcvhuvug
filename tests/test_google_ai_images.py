import base64
import unittest

import google_ai_images as google_images


class RequestTests(unittest.TestCase):
    def test_api_key_validation(self):
        self.assertTrue(google_images.api_key_is_valid("A" * 39))
        self.assertFalse(google_images.api_key_is_valid("short"))
        self.assertFalse(google_images.api_key_is_valid("has spaces " + "A" * 30))

    def test_request_supports_text_and_input_image(self):
        payload = google_images.build_request(
            "  make   a cat  ", input_image=(b"image", "image/jpeg")
        )
        parts = payload["contents"][0]["parts"]
        self.assertEqual(parts[0], {"text": "make a cat"})
        self.assertEqual(parts[1]["inlineData"]["mimeType"], "image/jpeg")
        self.assertEqual(
            base64.b64decode(parts[1]["inlineData"]["data"]), b"image"
        )
        self.assertEqual(
            payload["generationConfig"]["responseModalities"], ["TEXT", "IMAGE"]
        )

    def test_model_is_sanitized(self):
        self.assertEqual(google_images.normalize_model("bad/model"), google_images.DEFAULT_MODEL)
        self.assertEqual(google_images.normalize_model("gemini-test"), "gemini-test")


class ResponseTests(unittest.TestCase):
    def test_extracts_camel_and_snake_case_images(self):
        encoded = base64.b64encode(b"png").decode()
        payload = {
            "candidates": [{
                "content": {"parts": [
                    {"text": "done"},
                    {"inlineData": {"mimeType": "image/png", "data": encoded}},
                    {"inline_data": {"mime_type": "image/jpeg", "data": encoded}},
                ]}
            }]
        }
        images = google_images.extract_images(payload)
        self.assertEqual(len(images), 2)
        self.assertEqual(images[0]["data"], b"png")
        self.assertEqual(images[1]["mime_type"], "image/jpeg")

    def test_ignores_invalid_images(self):
        payload = {"candidates": [{"content": {"parts": [
            {"inlineData": {"mimeType": "image/png", "data": "not base64!"}},
            {"inlineData": {"mimeType": "text/plain", "data": "aGVsbG8="}},
        ]}}]}
        self.assertEqual(google_images.extract_images(payload), [])


class GenerationTests(unittest.TestCase):
    def test_generate_uses_header_and_returns_image(self):
        key = "A" * 39
        calls = []

        class Response:
            status_code = 200
            def json(self):
                return {"candidates": [{"content": {"parts": [
                    {"inlineData": {"mimeType": "image/png", "data": base64.b64encode(b"ok").decode()}}
                ]}}]}

        def post(url, **kwargs):
            calls.append((url, kwargs))
            return Response()

        images = google_images.generate_image(key, "a cat", post=post)
        self.assertEqual(images[0]["data"], b"ok")
        self.assertIn("gemini-nano-banana-3:generateContent", calls[0][0])
        self.assertEqual(calls[0][1]["headers"]["x-goog-api-key"], key)
        self.assertNotIn(key, calls[0][0])

    def test_error_never_contains_key(self):
        key = "A" * 39

        class Response:
            status_code = 400
            def json(self):
                return {"error": {"message": f"bad key {key}"}}

        with self.assertRaises(google_images.GoogleAIError) as caught:
            google_images.generate_image(key, "a cat", post=lambda *a, **k: Response())
        self.assertNotIn(key, str(caught.exception))
        self.assertIn("[hidden]", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
