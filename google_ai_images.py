"""Google AI image generation through the generateContent REST API."""

from __future__ import annotations

import base64
import re


DEFAULT_MODEL = "gemini-nano-banana-3"
API_BASE = "https://generativelanguage.googleapis.com/v1/models"


class GoogleAIError(Exception):
    pass


def normalize_api_key(value):
    return str(value or "").strip()


def api_key_is_valid(value):
    key = normalize_api_key(value)
    return bool(re.fullmatch(r"[A-Za-z0-9_-]{20,200}", key))


def normalize_model(value):
    model = str(value or "").strip() or DEFAULT_MODEL
    if not re.fullmatch(r"[A-Za-z0-9._-]+", model):
        return DEFAULT_MODEL
    return model


def build_request(prompt, *, input_image=None):
    prompt = " ".join(str(prompt or "").split())[:2000]
    if not prompt:
        raise ValueError("Image prompt is empty")
    parts = [{"text": prompt}]
    if input_image is not None:
        image_bytes, mime_type = input_image
        if not image_bytes:
            raise ValueError("Input image is empty")
        mime_type = str(mime_type or "image/jpeg")
        if not mime_type.startswith("image/"):
            raise ValueError("Input image must be an image")
        parts.append({
            "inlineData": {
                "mimeType": mime_type,
                "data": base64.b64encode(image_bytes).decode("ascii"),
            }
        })
    return {
        "contents": [{"parts": parts}],
        "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]},
    }


def extract_images(payload):
    if not isinstance(payload, dict):
        return []
    candidates = payload.get("candidates")
    if not isinstance(candidates, list):
        candidates = []
    parts = []
    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue
        content = candidate.get("content")
        if isinstance(content, dict) and isinstance(content.get("parts"), list):
            parts.extend(content["parts"])
    if not parts and isinstance(payload.get("parts"), list):
        parts = payload["parts"]
    images = []
    for part in parts:
        if not isinstance(part, dict):
            continue
        inline = part.get("inlineData") or part.get("inline_data") or {}
        if not isinstance(inline, dict):
            continue
        encoded = inline.get("data")
        mime_type = inline.get("mimeType") or inline.get("mime_type") or "image/png"
        if not encoded or not str(mime_type).startswith("image/"):
            continue
        try:
            decoded = base64.b64decode("".join(str(encoded).split()), validate=True)
        except (ValueError, TypeError):
            continue
        if decoded:
            images.append({"data": decoded, "mime_type": str(mime_type)})
    return images


def image_extension(mime_type):
    return {
        "image/jpeg": "jpg",
        "image/jpg": "jpg",
        "image/png": "png",
        "image/webp": "webp",
    }.get(str(mime_type or "").lower(), "png")


def _safe_error_message(payload, status_code, api_key):
    error = payload.get("error") if isinstance(payload, dict) else None
    if isinstance(error, dict):
        message = str(error.get("message") or "Google AI request failed")
    else:
        message = f"Google AI request failed (HTTP {status_code})"
    message = re.sub(r"AIza[A-Za-z0-9_-]{10,}", "[hidden]", message)
    return message.replace(api_key, "[hidden]")[:300]


def generate_image(
    api_key,
    prompt,
    *,
    model=DEFAULT_MODEL,
    input_image=None,
    timeout=60,
    post=None,
    api_base=API_BASE,
):
    api_key = normalize_api_key(api_key)
    if not api_key_is_valid(api_key):
        raise GoogleAIError("Google AI API key is missing or invalid")
    model = normalize_model(model)
    try:
        payload = build_request(prompt, input_image=input_image)
    except ValueError as exc:
        raise GoogleAIError(str(exc)) from exc
    if post is None:
        import requests
        post = requests.post
    url = f"{api_base.rstrip('/')}/{model}:generateContent"
    try:
        response = post(
            url,
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json=payload,
            timeout=timeout,
        )
        try:
            data = response.json()
        except (ValueError, TypeError):
            raise GoogleAIError("Google AI returned an invalid response")
        if response.status_code >= 400 or (isinstance(data, dict) and data.get("error")):
            raise GoogleAIError(_safe_error_message(data, response.status_code, api_key))
        images = extract_images(data)
        if not images:
            raise GoogleAIError("Google AI did not return an image; check the prompt or model access")
        return images
    except GoogleAIError:
        raise
    except Exception as exc:
        raise GoogleAIError(f"Google AI connection failed: {type(exc).__name__}") from exc
