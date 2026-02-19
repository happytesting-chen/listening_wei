"""
OCR extraction module using PaddleOCR.
Reads worksheet images and returns structured text lines with bounding boxes.
"""

import logging
from pathlib import Path
from typing import List, Tuple

from paddleocr import PaddleOCR

logger = logging.getLogger(__name__)

_ocr_instance = None


def _get_ocr() -> PaddleOCR:
    global _ocr_instance
    if _ocr_instance is None:
        _ocr_instance = PaddleOCR(
            use_angle_cls=True,
            lang="ch",
            show_log=False,
            use_gpu=False,
        )
    return _ocr_instance


def _group_into_lines(
    results: list, y_threshold: float = 15.0
) -> List[Tuple[float, str]]:
    """
    Group OCR bounding-box results into logical text lines.
    Returns list of (avg_y, concatenated_text) sorted top-to-bottom.
    """
    if not results or not results[0]:
        return []

    boxes_texts = []
    for item in results[0]:
        box = item[0]
        text = item[1][0]
        confidence = item[1][1]
        if confidence < 0.5:
            continue
        y_center = (box[0][1] + box[2][1]) / 2.0
        x_center = (box[0][0] + box[2][0]) / 2.0
        boxes_texts.append((y_center, x_center, text))

    boxes_texts.sort(key=lambda t: (t[0], t[1]))

    lines: List[Tuple[float, str]] = []
    if not boxes_texts:
        return lines

    current_y = boxes_texts[0][0]
    current_parts: list = [(boxes_texts[0][1], boxes_texts[0][2])]

    for y_c, x_c, txt in boxes_texts[1:]:
        if abs(y_c - current_y) <= y_threshold:
            current_parts.append((x_c, txt))
        else:
            current_parts.sort(key=lambda p: p[0])
            merged = " ".join(p[1] for p in current_parts)
            lines.append((current_y, merged))
            current_y = y_c
            current_parts = [(x_c, txt)]

    if current_parts:
        current_parts.sort(key=lambda p: p[0])
        merged = " ".join(p[1] for p in current_parts)
        lines.append((current_y, merged))

    return lines


def extract_text_from_image(image_path: str) -> List[str]:
    """Run OCR on a single image file and return ordered text lines."""
    ocr = _get_ocr()
    logger.info("Running OCR on %s", image_path)
    results = ocr.ocr(image_path, cls=True)
    lines = _group_into_lines(results)
    return [text for _, text in lines]


def extract_all_images(input_dir: str) -> List[Tuple[str, List[str]]]:
    """
    Process all images in input_dir sorted by filename.
    Returns list of (filename, [text_lines]).
    """
    input_path = Path(input_dir)
    extensions = {".jpg", ".jpeg", ".png", ".bmp", ".tiff"}
    image_files = sorted(
        f
        for f in input_path.iterdir()
        if f.suffix.lower() in extensions and f.is_file()
    )

    if not image_files:
        logger.warning("No image files found in %s", input_dir)
        return []

    results = []
    for img_file in image_files:
        lines = extract_text_from_image(str(img_file))
        results.append((img_file.name, lines))
        logger.info(
            "Extracted %d lines from %s", len(lines), img_file.name
        )

    return results
