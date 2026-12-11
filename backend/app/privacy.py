"""Privacy filter, run before a photo is stored or sent to any model.

1. Reads the capture time from EXIF (needed for the heat rule).
2. Blurs every detected face (OpenCV YuNet; Haar cascade fallback).
3. Re-encodes the image as JPEG, which drops all EXIF metadata, including GPS.

Faces are blurred locally on purpose: the Azure Face API is a Limited Access service, and
SiteGuard never needs to identify a person.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import ExifTags, Image, ImageOps

YUNET = Path(__file__).parent / "assets" / "face_detection_yunet_2023mar.onnx"
MAX_SIDE = 1600  # keeps model tokens and upload size down


@dataclass
class FilteredPhoto:
    jpeg: bytes
    faces_blurred: int
    exif_time: str | None  # "YYYY-MM-DDTHH:MM:SS" local camera time
    width: int
    height: int


def _exif_time(img: Image.Image) -> str | None:
    try:
        exif = img.getexif()
        sub = exif.get_ifd(ExifTags.IFD.Exif)
        raw = sub.get(ExifTags.Base.DateTimeOriginal) or exif.get(ExifTags.Base.DateTime)
        if raw:
            d, t = str(raw).strip().split(" ")
            return f"{d.replace(':', '-')}T{t}"
    except Exception:  # noqa: BLE001 - EXIF is often broken; time is optional
        return None
    return None


@lru_cache
def _yunet():
    if YUNET.exists() and hasattr(cv2, "FaceDetectorYN"):
        return cv2.FaceDetectorYN.create(str(YUNET), "", (320, 320), 0.6, 0.3, 5000)
    return None


@lru_cache
def _haar():
    return cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")


def detect_faces(bgr: np.ndarray) -> list[tuple[int, int, int, int]]:
    h, w = bgr.shape[:2]
    det = _yunet()
    if det is not None:
        det.setInputSize((w, h))
        _, faces = det.detect(bgr)
        if faces is None:
            return []
        return [tuple(int(v) for v in f[:4]) for f in faces]
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    return [tuple(map(int, r)) for r in _haar().detectMultiScale(gray, 1.1, 5, minSize=(20, 20))]


def blur_faces(bgr: np.ndarray, boxes) -> np.ndarray:
    out = bgr.copy()
    h, w = out.shape[:2]
    for x, y, bw, bh in boxes:
        # pad the box so hair, ears and chin are covered too
        px, py = int(bw * 0.25), int(bh * 0.3)
        x0, y0 = max(0, x - px), max(0, y - py)
        x1, y1 = min(w, x + bw + px), min(h, y + bh + py)
        if x1 <= x0 or y1 <= y0:
            continue
        roi = out[y0:y1, x0:x1]
        k = max(15, (max(x1 - x0, y1 - y0) // 2) | 1)
        out[y0:y1, x0:x1] = cv2.GaussianBlur(roi, (k, k), 0)
    return out


def filter_photo(data: bytes) -> FilteredPhoto:
    img = Image.open(io.BytesIO(data))
    exif_time = _exif_time(img)
    img = ImageOps.exif_transpose(img).convert("RGB")
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    bgr = cv2.cvtColor(np.asarray(img), cv2.COLOR_RGB2BGR)
    boxes = detect_faces(bgr)
    bgr = blur_faces(bgr, boxes)
    ok, buf = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, 88])
    if not ok:
        raise ValueError("could not encode image")
    return FilteredPhoto(buf.tobytes(), len(boxes), exif_time, bgr.shape[1], bgr.shape[0])
