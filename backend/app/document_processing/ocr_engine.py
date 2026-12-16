"""B1 / State 8.1: OCR engine — trích xuất văn bản từ ảnh và PDF scan.

Kế thừa thiết kế EasyOCR (tiếng Việt + tiếng Anh) + Pytesseract fallback từ PR #14
(DanhHocCode) và bổ sung:
- Thread-safe lazy loading & LRU caching cho EasyOCR Reader.
- Cấu hình thiết bị tường minh (auto / cpu / cuda) với fallback an toàn có cảnh báo.
- Giới hạn kích thước pixel chống decompression bomb.
- Kết quả có cấu trúc (`OCRResult`) phân biệt trạng thái (ok / empty / disabled /
  unavailable / invalid_image / error) và độ tin cậy trung bình.

Lưu ý phạm vi: OCR chỉ trích xuất văn bản hiển thị trong ảnh/scan; không thay thế
phân tích ngữ nghĩa hoàn chỉnh cho biểu đồ phức tạp, công thức toán học nhiều tầng
hay sơ đồ thuật toán thuần hình họa.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import io
import logging
import os
from pathlib import Path
import threading
from typing import Any

import numpy as np
from PIL import Image

from app.core.config import settings

logger = logging.getLogger("app.document_processing.ocr_engine")

DEFAULT_LANGUAGES: tuple[str, ...] = ("vi", "en")
_REPO_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_MODEL_DIR = _REPO_ROOT / "data" / "runtime" / "ocr_models"
_REQUIRED_EASYOCR_MODELS = ("craft_mlt_25k.pth", "latin_g2.pth")
_READER_LOAD_LOCK = threading.Lock()
_OCR_UNAVAILABLE_WARNED = False


@dataclass(frozen=True)
class OCRResult:
    """Structured OCR output separating text, confidence, backend, and status."""

    text: str
    status: str  # "ok" | "empty" | "disabled" | "unavailable" | "invalid_image" | "error"
    avg_confidence: float | None = None
    low_confidence: bool = False
    backend: str = "none"  # "easyocr" | "tesseract" | "none"
    device: str = "none"   # "cuda" | "cpu" | "none"
    box_count: int = 0
    dropped_low_conf_boxes: int = 0


def _parse_languages(languages: str | tuple[str, ...] | list[str] | None) -> tuple[str, ...]:
    if not languages:
        raw = settings.OCR_LANGUAGES
        items = [part.strip() for part in raw.split(",") if part.strip()]
        return tuple(items) if items else DEFAULT_LANGUAGES
    if isinstance(languages, str):
        items = [part.strip() for part in languages.split(",") if part.strip()]
        return tuple(items) if items else DEFAULT_LANGUAGES
    items = [str(part).strip() for part in languages if str(part).strip()]
    return tuple(items) if items else DEFAULT_LANGUAGES


def _has_cached_easyocr_models(directory: Path) -> bool:
    return directory.is_dir() and all((directory / name).is_file() for name in _REQUIRED_EASYOCR_MODELS)


def _is_dir_writable(directory: Path) -> bool:
    try:
        directory.mkdir(parents=True, exist_ok=True)
        probe = directory / ".write_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def _resolve_model_storage() -> tuple[str | None, bool]:
    """Chọn thư mục lưu weights EasyOCR an toàn cho cả sandbox, local và Docker."""
    configured = settings.OCR_MODEL_DIR or os.environ.get("OCR_MODEL_DIR")
    if configured:
        model_dir = Path(configured)
        if _has_cached_easyocr_models(model_dir):
            return str(model_dir), False
        model_dir.mkdir(parents=True, exist_ok=True)
        return str(model_dir), True

    if _has_cached_easyocr_models(_DEFAULT_MODEL_DIR):
        return str(_DEFAULT_MODEL_DIR), False

    home_model_dir = Path.home() / ".EasyOCR" / "model"
    if _has_cached_easyocr_models(home_model_dir) and os.access(home_model_dir, os.R_OK):
        return str(home_model_dir), False

    if _is_dir_writable(home_model_dir):
        return None, True

    _DEFAULT_MODEL_DIR.mkdir(parents=True, exist_ok=True)
    return str(_DEFAULT_MODEL_DIR), True


@lru_cache(maxsize=4)
def _load_cached_easyocr_reader(
    languages: tuple[str, ...],
    gpu: bool,
    model_dir: str | None,
    download_enabled: bool,
) -> Any:
    import easyocr

    logger.info(
        "Initializing EasyOCR reader (langs=%s, gpu=%s, model_dir=%s, download=%s)",
        list(languages),
        gpu,
        model_dir or "default",
        download_enabled,
    )
    return easyocr.Reader(
        list(languages),
        gpu=gpu,
        model_storage_directory=model_dir,
        download_enabled=download_enabled,
        verbose=False,
    )


def _get_easyocr_reader(
    languages: tuple[str, ...],
    gpu: bool,
    model_dir: str | None,
    download_enabled: bool,
) -> Any:
    """Thread-safe lazy loader & cache for EasyOCR Reader."""
    with _READER_LOAD_LOCK:
        return _load_cached_easyocr_reader(languages, gpu, model_dir, download_enabled)


_get_easyocr_reader.cache_clear = _load_cached_easyocr_reader.cache_clear
_get_easyocr_reader.cache_info = _load_cached_easyocr_reader.cache_info


def _detect_gpu(device: str | None = None) -> bool:
    mode = (device or settings.OCR_DEVICE or "auto").strip().lower()
    if mode == "cpu":
        return False
    if mode not in {"auto", "cuda"}:
        logger.warning("Unknown OCR_DEVICE '%s'; defaulting to auto.", mode)
        mode = "auto"
    try:
        import torch

        available = bool(torch.cuda.is_available())
        if mode == "cuda" and not available:
            logger.warning("OCR_DEVICE=cuda requested but CUDA is unavailable; falling back to CPU.")
        return available
    except Exception:
        return False


def _to_rgb_pil(image_input: bytes | bytearray | Path | Image.Image | np.ndarray) -> Image.Image:
    if isinstance(image_input, Image.Image):
        img = image_input
    elif isinstance(image_input, np.ndarray):
        img = Image.fromarray(image_input)
    elif isinstance(image_input, Path):
        with Image.open(image_input) as opened:
            opened.load()
            img = opened.copy()
    elif isinstance(image_input, (bytes, bytearray)):
        with Image.open(io.BytesIO(image_input)) as opened:
            w, h = opened.size
            if w <= 0 or h <= 0:
                raise ValueError("Image dimensions must be positive.")
            if w * h > settings.OCR_MAX_IMAGE_PIXELS:
                raise ValueError(
                    f"Image exceeds maximum pixel limit ({w * h} > {settings.OCR_MAX_IMAGE_PIXELS})."
                )
            opened.load()
            img = opened.copy()
    else:
        raise TypeError(f"Unsupported image input type: {type(image_input).__name__}")

    w, h = img.size
    if w <= 0 or h <= 0:
        raise ValueError("Image dimensions must be positive.")
    if w * h > settings.OCR_MAX_IMAGE_PIXELS:
        raise ValueError(
            f"Image exceeds maximum pixel limit ({w * h} > {settings.OCR_MAX_IMAGE_PIXELS})."
        )

    if img.mode == "RGBA":
        background = Image.new("RGB", img.size, (255, 255, 255))
        background.paste(img, mask=img.split()[3])
        return background
    if img.mode != "RGB":
        return img.convert("RGB")
    return img


def _prepare_image_array(
    image_input: bytes | bytearray | Path | Image.Image | np.ndarray,
    *,
    max_side: int | None = None,
) -> tuple[Image.Image, np.ndarray]:
    img = _to_rgb_pil(image_input)
    limit = max_side or settings.OCR_MAX_IMAGE_SIDE
    w, h = img.size

    if max(w, h) > limit:
        scale = limit / float(max(w, h))
        new_size = (max(1, int(round(w * scale))), max(1, int(round(h * scale))))
        img = img.resize(new_size, Image.Resampling.LANCZOS)
    elif h < 80 and w < 600:
        # Upscale nhẹ giúp nhận diện chữ cỡ nhỏ trên ảnh chụp màn hình rõ hơn
        img = img.resize((w * 2, h * 2), Image.Resampling.BICUBIC)

    return img, np.asarray(img)


def _sort_and_join_boxes_with_stats(
    detections: list[Any],
    *,
    min_confidence: float,
) -> tuple[str, float | None, int, int]:
    """Sắp xếp bounding box theo thứ tự đọc tự nhiên (trên→dưới, trái→phải) kèm thống kê độ tin cậy."""
    items: list[tuple[float, float, float, str, float]] = []
    dropped = 0
    for det in detections:
        if not isinstance(det, (list, tuple)) or len(det) < 3:
            continue
        bbox, text, conf = det[0], str(det[1]).strip(), float(det[2])
        if not text:
            continue
        if conf < min_confidence:
            dropped += 1
            continue
        xs = [float(pt[0]) for pt in bbox]
        ys = [float(pt[1]) for pt in bbox]
        y_top = min(ys)
        y_bottom = max(ys)
        y_center = (y_top + y_bottom) / 2.0
        line_h = max(8.0, y_bottom - y_top)
        x_left = min(xs)
        items.append((y_center, line_h, x_left, text, conf))

    if not items:
        return "", None, 0, dropped

    # Gom các box cùng một dòng (chênh lệch y_center nhỏ hơn ~0.6 chiều cao dòng)
    items.sort(key=lambda item: (item[0], item[2]))
    lines: list[list[tuple[float, float, float, str, float]]] = []
    for item in items:
        if not lines:
            lines.append([item])
            continue
        last_line = lines[-1]
        avg_y = sum(x[0] for x in last_line) / len(last_line)
        avg_h = sum(x[1] for x in last_line) / len(last_line)
        if abs(item[0] - avg_y) <= max(10.0, avg_h * 0.6):
            last_line.append(item)
        else:
            lines.append([item])

    rendered_lines: list[str] = []
    for line in lines:
        line.sort(key=lambda item: item[2])
        rendered_lines.append(" ".join(item[3] for item in line))

    avg_conf = round(sum(item[4] for item in items) / len(items), 4)
    return "\n".join(rendered_lines).strip(), avg_conf, len(items), dropped


def _sort_and_join_boxes(detections: list[Any], *, min_confidence: float) -> str:
    """Backward-compatible helper returning only reading-order joined text."""
    text, _, _, _ = _sort_and_join_boxes_with_stats(detections, min_confidence=min_confidence)
    return text


def _ocr_with_easyocr(
    arr: np.ndarray,
    languages: tuple[str, ...],
    min_confidence: float,
    *,
    device: str | None = None,
) -> OCRResult:
    model_dir, download_enabled = _resolve_model_storage()
    gpu = _detect_gpu(device)
    actual_device = "cuda" if gpu else "cpu"
    try:
        reader = _get_easyocr_reader(languages, gpu, model_dir, download_enabled)
        detections = reader.readtext(arr, detail=1, paragraph=False)
    except RuntimeError as exc:
        if gpu:
            logger.warning("EasyOCR GPU failed (%s); falling back to CPU with explicit warning.", exc)
            try:
                import torch
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
            except Exception:
                pass
            actual_device = "cpu"
            reader = _get_easyocr_reader(languages, False, model_dir, download_enabled)
            detections = reader.readtext(arr, detail=1, paragraph=False)
        else:
            raise

    text, avg_conf, box_count, dropped = _sort_and_join_boxes_with_stats(
        detections, min_confidence=min_confidence
    )
    if not text:
        return OCRResult(
            text="",
            status="empty",
            avg_confidence=None,
            low_confidence=False,
            backend="easyocr",
            device=actual_device,
            box_count=0,
            dropped_low_conf_boxes=dropped,
        )
    low_conf = avg_conf is not None and avg_conf < settings.OCR_LOW_CONFIDENCE_THRESHOLD
    return OCRResult(
        text=text,
        status="ok",
        avg_confidence=avg_conf,
        low_confidence=low_conf,
        backend="easyocr",
        device=actual_device,
        box_count=box_count,
        dropped_low_conf_boxes=dropped,
    )


def _ocr_with_tesseract(pil_img: Image.Image, languages: tuple[str, ...]) -> OCRResult:
    import pytesseract

    lang_map = {"vi": "vie", "en": "eng"}
    tess_langs = "+".join(lang_map.get(lang, lang) for lang in languages)
    text = pytesseract.image_to_string(pil_img, lang=tess_langs).strip()
    return OCRResult(
        text=text,
        status="ok" if text else "empty",
        avg_confidence=None,
        low_confidence=False,
        backend="tesseract",
        device="cpu",
        box_count=len(text.splitlines()) if text else 0,
    )


def is_ocr_available() -> bool:
    """Kiểm tra có ít nhất một OCR backend khả dụng hay không."""
    try:
        import easyocr  # noqa: F401
        return True
    except ImportError:
        pass
    try:
        import pytesseract

        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


def extract_image_ocr(
    image_input: bytes | bytearray | Path | Image.Image | np.ndarray,
    *,
    languages: str | tuple[str, ...] | list[str] | None = None,
    min_confidence: float | None = None,
    max_side: int | None = None,
    device: str | None = None,
) -> OCRResult:
    """Trích xuất văn bản có cấu trúc từ ảnh (EasyOCR primary, Pytesseract fallback)."""
    global _OCR_UNAVAILABLE_WARNED

    if not settings.OCR_ENABLED:
        return OCRResult(text="", status="disabled")

    langs = _parse_languages(languages)
    conf_threshold = settings.OCR_MIN_CONFIDENCE if min_confidence is None else min_confidence
    try:
        pil_img, arr = _prepare_image_array(image_input, max_side=max_side)
    except Exception as exc:
        logger.debug("Skipping unreadable image for OCR: %s", exc)
        return OCRResult(text="", status="invalid_image")

    easyocr_missing = False
    easyocr_error: Exception | None = None

    # 1. Primary: EasyOCR
    try:
        return _ocr_with_easyocr(arr, langs, conf_threshold, device=device)
    except ImportError:
        easyocr_missing = True
    except Exception as exc:
        easyocr_error = exc
        logger.warning("EasyOCR failed (%s); attempting Tesseract fallback if available.", exc)

    # 2. Optional fallback: Tesseract
    try:
        return _ocr_with_tesseract(pil_img, langs)
    except Exception:
        if easyocr_missing:
            if not _OCR_UNAVAILABLE_WARNED:
                logger.warning("No OCR backend available (install easyocr or pytesseract + tesseract-ocr).")
                _OCR_UNAVAILABLE_WARNED = True
            return OCRResult(text="", status="unavailable")
        if easyocr_error is not None:
            return OCRResult(text="", status="error")
        return OCRResult(text="", status="unavailable")


def extract_text_from_image(
    image_input: bytes | bytearray | Path | Image.Image | np.ndarray,
    *,
    languages: str | tuple[str, ...] | list[str] | None = None,
    min_confidence: float | None = None,
    max_side: int | None = None,
) -> str:
    """Backward-compatible wrapper returning plain OCR text (empty string on failure)."""
    return extract_image_ocr(
        image_input,
        languages=languages,
        min_confidence=min_confidence,
        max_side=max_side,
    ).text
