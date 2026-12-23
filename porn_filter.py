"""Local-only nudity classification helpers backed by the Blue-Eye model.

Blue-Eye (DINOv3 ViT-L/16 backbone) classifies each image into
safe / suggestive / explicit. Images are passed directly from memory and
videos are sampled locally with OpenCV after being written to a private
temporary file. No media is uploaded anywhere.

Label mapping used by the bot:
    explicit   -> ``explicit`` (auto-ban policy)
    suggestive -> ``nudity``  (delete + warning policy)
    safe       -> ``None``
"""

from __future__ import annotations

import hashlib
import io
import math
import os
import re
import tempfile
import threading
from collections import OrderedDict
from typing import Any


_EXPLICIT_THRESHOLDS = {
    "FEMALE_GENITALIA_EXPOSED": 0.82,
    "MALE_GENITALIA_EXPOSED": 0.82,
    "ANUS_EXPOSED": 0.85,
}
_NUDITY_THRESHOLDS = {
    "FEMALE_GENITALIA_EXPOSED": 0.45,
    "MALE_GENITALIA_EXPOSED": 0.45,
    "ANUS_EXPOSED": 0.50,
    "FEMALE_BREAST_EXPOSED": 0.68,
    "BUTTOCKS_EXPOSED": 0.72,
}

_MODEL_ID = os.environ.get("BLUE_EYE_MODEL_ID", "pp1618/Blue-Eye")
_SCAN_SIZE = int(os.environ.get("BLUE_EYE_SCAN_SIZE", "256") or 256)
_MIN_SUGGESTIVE_PROB = float(os.environ.get("BLUE_EYE_MIN_SUGGESTIVE", "0.60"))

# Borderline refinement: when the quick pass lands in this band, a second,
# higher-resolution pass decides the outcome. Clear cases never pay this cost.
_REFINE_LOW = float(os.environ.get("BLUE_EYE_REFINE_LOW", "0.35"))
_REFINE_HIGH = float(os.environ.get("BLUE_EYE_REFINE_HIGH", "0.65"))
_REFINE_PROB = float(os.environ.get("BLUE_EYE_REFINE_MIN_PROB", "0.55"))
_REFINE_SIZE = int(os.environ.get("BLUE_EYE_REFINE_SIZE", "448") or 448)

# Identical media (same bytes) is not re-scanned; verdicts are cached in RAM.
_CACHE_MAX = int(os.environ.get("BLUE_EYE_CACHE_MAX", "2048") or 2048)
_VERDICT_CACHE: "OrderedDict[str, None | str]" = OrderedDict()
_CACHE_LOCK = threading.Lock()

# A single lock guards model loading and inference.
_INFERENCE_LOCK = threading.Lock()
_MODEL: Any = None


_CACHE_MISS = object()


def _cache_get(key: str):
    with _CACHE_LOCK:
        if key in _VERDICT_CACHE:
            _VERDICT_CACHE.move_to_end(key)
            return _VERDICT_CACHE[key]
    return _CACHE_MISS


def _cache_put(key: str, value: None | str) -> None:
    with _CACHE_LOCK:
        _VERDICT_CACHE[key] = value
        _VERDICT_CACHE.move_to_end(key)
        while len(_VERDICT_CACHE) > _CACHE_MAX:
            _VERDICT_CACHE.popitem(last=False)


def _data_key(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def classify_detections(detections: Any) -> None | str:
    """Return ``explicit``, ``nudity``, or ``None`` for NudeNet-style detections.

    Kept for compatibility with existing callers and tests.
    """
    if not isinstance(detections, (list, tuple)):
        return None

    result: None | str = None
    for detection in detections:
        if not isinstance(detection, dict):
            continue
        label = detection.get("class")
        score = detection.get("score")
        if not isinstance(label, str) or isinstance(score, bool):
            continue
        try:
            numeric_score = float(score)
        except (TypeError, ValueError, OverflowError):
            continue
        if not math.isfinite(numeric_score):
            continue

        if label in _EXPLICIT_THRESHOLDS and numeric_score >= _EXPLICIT_THRESHOLDS[label]:
            return "explicit"
        if label in _NUDITY_THRESHOLDS and numeric_score >= _NUDITY_THRESHOLDS[label]:
            result = "nudity"
    return result


def _blue_eye_label_to_outcome(label: Any, probabilities: Any) -> None | str:
    """Map a Blue-Eye prediction to the bot's policy labels."""
    if not isinstance(label, str):
        return None
    label = label.strip().lower()
    if label == "explicit":
        return "explicit"
    if label == "suggestive":
        try:
            prob = float((probabilities or {}).get("suggestive", 0.0))
        except (TypeError, ValueError, AttributeError):
            prob = 0.0
        if math.isfinite(prob) and prob >= _MIN_SUGGESTIVE_PROB:
            return "nudity"
    return None


def _load_model_locked() -> Any:
    """Load Blue-Eye once; callers must hold ``_INFERENCE_LOCK``."""
    global _MODEL
    if _MODEL is None:
        import torch
        from blue_eye_modeling import BlueEyeClassifier

        token = (
            os.environ.get("HF_TOKEN")
            or os.environ.get("HUGGING_FACE_HUB_TOKEN")
            or None
        )
        _MODEL = BlueEyeClassifier.from_pretrained(
            _MODEL_ID, device="cpu", token=token
        )
        if _SCAN_SIZE and _SCAN_SIZE != 512:
            preprocessing = _MODEL.config.get("preprocessing")
            if isinstance(preprocessing, dict):
                preprocessing["crop_size"] = _SCAN_SIZE
                preprocessing["resize_shortest_edge"] = round(
                    _SCAN_SIZE * 537 / 512
                )
        try:
            torch.set_num_threads(
                int(os.environ.get("BLUE_EYE_TORCH_THREADS", str(os.cpu_count() or 4)))
            )
        except (TypeError, ValueError):
            pass
    return _MODEL


def preload_detector() -> None:
    """Warm the local model before moderation traffic arrives."""
    with _INFERENCE_LOCK:
        model = _load_model_locked()
        import numpy as np
        import torch
        from PIL import Image
        from blue_eye_modeling import normalize, preprocess_uint8

        probe = Image.new("RGB", (640, 480), (128, 128, 128))
        arr = np.stack([preprocess_uint8(probe, model.config)])
        x = normalize(torch.from_numpy(arr), model.config)
        model.predict_proba(x, autocast_dtype=None)


def _classify_pil_images(images: list[Any]) -> list[tuple[Any, Any]]:
    """Run Blue-Eye over PIL images; returns (label, probabilities) per image."""
    import numpy as np
    import torch
    from blue_eye_modeling import normalize, preprocess_uint8

    with _INFERENCE_LOCK:
        model = _load_model_locked()
        arrs = np.stack([preprocess_uint8(img, model.config) for img in images])
        x = normalize(torch.from_numpy(arrs), model.config)
        probs = model.predict_proba(x, autocast_dtype=None).cpu().numpy()
    labels = model.labels
    results: list[tuple[Any, Any]] = []
    for pr in probs:
        label = labels[int(pr.argmax())]
        results.append((label, {c: float(p) for c, p in zip(labels, pr)}))
    return results


def _refine_preprocessing_config(model: Any) -> dict:
    base = model.config
    preprocessing = dict(base.get("preprocessing") or {})
    preprocessing["crop_size"] = _REFINE_SIZE
    preprocessing["resize_shortest_edge"] = round(_REFINE_SIZE * 537 / 512)
    refined = dict(base)
    refined["preprocessing"] = preprocessing
    return refined


def _classify_single_refined(image: Any, model: Any) -> tuple[Any, dict]:
    """One high-resolution pass for a borderline image; lock must be held."""
    import numpy as np
    import torch
    from blue_eye_modeling import normalize, preprocess_uint8

    config = _refine_preprocessing_config(model)
    arrs = np.stack([preprocess_uint8(image, config)])
    x = normalize(torch.from_numpy(arrs), config)
    probs = model.predict_proba(x, autocast_dtype=None).cpu().numpy()
    pr = probs[0]
    label = model.labels[int(pr.argmax())]
    return label, {c: float(p) for c, p in zip(model.labels, pr)}


def _outcomes_for_images(images: list[Any]) -> list[None | str]:
    outcomes: list[None | str] = []
    with _INFERENCE_LOCK:
        model = _load_model_locked()
        results = []
        import numpy as np
        import torch
        from blue_eye_modeling import normalize, preprocess_uint8

        arrs = np.stack([preprocess_uint8(img, model.config) for img in images])
        x = normalize(torch.from_numpy(arrs), model.config)
        probs = model.predict_proba(x, autocast_dtype=None).cpu().numpy()
        for pr in probs:
            label = model.labels[int(pr.argmax())]
            results.append((label, {c: float(p) for c, p in zip(model.labels, pr)}))

        for image, (label, probabilities) in zip(images, results):
            outcome = _blue_eye_label_to_outcome(label, probabilities)
            if outcome is None and label.strip().lower() == "suggestive":
                try:
                    prob = float((probabilities or {}).get("suggestive", 0.0))
                except (TypeError, ValueError, AttributeError):
                    prob = 0.0
                if _REFINE_LOW <= prob < _MIN_SUGGESTIVE_PROB:
                    refined_label, refined_probs = _classify_single_refined(image, model)
                    refined_label = str(refined_label).strip().lower()
                    if refined_label == "explicit":
                        outcome = "explicit"
                    elif refined_label == "suggestive":
                        try:
                            refined_prob = float((refined_probs or {}).get("suggestive", 0.0))
                        except (TypeError, ValueError, AttributeError):
                            refined_prob = 0.0
                        if math.isfinite(refined_prob) and refined_prob >= _REFINE_PROB:
                            outcome = "nudity"
            outcomes.append(outcome)
    return outcomes


def classify_image_bytes(data: bytes | bytearray | memoryview) -> None | str:
    """Classify encoded image bytes locally using Blue-Eye."""
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise TypeError("image data must be bytes-like")
    if not data:
        raise ValueError("image data must not be empty")

    from PIL import Image

    key = _data_key(bytes(data))
    cached = _cache_get(key)
    if cached is not _CACHE_MISS:
        return cached

    image = Image.open(io.BytesIO(bytes(data))).convert("RGB")
    verdict = _outcomes_for_images([image])[0]
    _cache_put(key, verdict)
    return verdict


def _validated_max_frames(max_frames: int) -> int:
    if isinstance(max_frames, bool) or not isinstance(max_frames, int):
        raise TypeError("max_frames must be an integer")
    if max_frames <= 0:
        raise ValueError("max_frames must be greater than zero")
    return max_frames


def _video_positions(frame_count: int, max_frames: int) -> list[int]:
    """Choose unique, evenly spaced frame indices including both endpoints."""
    count = min(frame_count, max_frames)
    if count <= 1:
        return [0] if frame_count else []
    positions = [round(i * (frame_count - 1) / (count - 1)) for i in range(count)]
    # Rounding can duplicate positions for unusual CAP_PROP_FRAME_COUNT values.
    return list(dict.fromkeys(positions))


def classify_video_bytes(
    data: bytes | bytearray | memoryview,
    suffix: str = ".mp4",
    max_frames: int = 30,
) -> None | str:
    """Sample a video locally and classify up to ``max_frames`` frames.

    A restrictive temporary file is always removed, including when decoding
    or model inference raises an exception. A video with no readable frames is
    an error, not a clean/violating classification.
    """
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise TypeError("video data must be bytes-like")
    if not data:
        raise ValueError("video data must not be empty")
    max_frames = _validated_max_frames(max_frames)
    if not isinstance(suffix, str) or not re.fullmatch(r"\.[A-Za-z0-9]{1,12}", suffix):
        suffix = ".mp4"

    import cv2
    from PIL import Image

    key = _data_key(bytes(data))
    cached = _cache_get(key)
    if cached is not _CACHE_MISS:
        return cached

    temp_path: str | None = None
    capture = None
    try:
        with tempfile.NamedTemporaryFile(prefix="blue-eye-", suffix=suffix, delete=False) as temp:
            temp_path = temp.name
            temp.write(bytes(data))
        capture = cv2.VideoCapture(temp_path)
        if not capture.isOpened():
            raise RuntimeError("OpenCV could not open the video")

        frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if frame_count <= 0:
            # Some containers do not report frame counts. Count a first pass,
            # then seek to evenly spaced indices in a second pass.
            frame_count = 0
            while True:
                ok, _frame = capture.read()
                if not ok:
                    break
                frame_count += 1
            if frame_count == 0:
                raise RuntimeError("video contains no readable frames")

        positions = _video_positions(frame_count, max_frames)
        frames: list[Any] = []
        readable_frames = 0
        for position in positions:
            if not capture.set(cv2.CAP_PROP_POS_FRAMES, position):
                # Some backends return False despite successfully seeking;
                # attempt the read and only treat unreadable frames as skips.
                pass
            ok, frame = capture.read()
            if not ok:
                continue
            readable_frames += 1
            frames.append(Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)))

        if readable_frames == 0:
            raise RuntimeError("video contains no readable sampled frames")
        outcomes = _outcomes_for_images(frames)
        if "explicit" in outcomes:
            verdict = "explicit"
        elif "nudity" in outcomes:
            verdict = "nudity"
        else:
            verdict = None
        _cache_put(key, verdict)
        return verdict
    finally:
        try:
            if capture is not None:
                capture.release()
        finally:
            if temp_path is not None:
                try:
                    os.unlink(temp_path)
                except FileNotFoundError:
                    pass


def classify_media_bytes(
    data: bytes | bytearray | memoryview,
    media_type: str,
    suffix: str = ".mp4",
) -> None | str:
    """Dispatch image or video bytes to the matching local classifier."""
    if not isinstance(media_type, str):
        raise TypeError("media_type must be a string")
    kind = media_type.strip().lower().split(";", 1)[0]
    if kind.startswith("image/") or kind in {"image", "photo", "picture"}:
        return classify_image_bytes(data)
    if kind.startswith("video/") or kind in {"video", "animation", "gif"}:
        return classify_video_bytes(data, suffix=suffix)
    raise ValueError(f"unsupported media type: {media_type}")
