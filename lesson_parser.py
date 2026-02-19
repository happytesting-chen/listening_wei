"""
Lesson parser: takes raw OCR text lines and structures them into lessons.
"""

import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Tuple

logger = logging.getLogger(__name__)

HEADER_PATTERN = re.compile(
    r"听写\s*[（(]\s*([一二三四五六七八九十百千]+)\s*[）)]"
)

TITLE_PATTERN = re.compile(
    r"第\s*([一二三四五六七八九十百千\d]+)\s*课\s*[《<](.+?)[》>]"
)

ITEM_PATTERN = re.compile(r"^\s*(\d+)[.\s、．]+(.+)$")

STAR_PATTERN = re.compile(r"^\s*[*＊★☆✦✧⁎∗]+\s*(.+)$")

DATE_PATTERN = re.compile(
    r"(\d{4})\s*[年./\-]\s*(\d{1,2})\s*[月./\-]\s*(\d{1,2})\s*日?"
)

CN_NUM_MAP = {
    "一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
    "六": 6, "七": 7, "八": 8, "九": 9, "十": 10,
    "十一": 11, "十二": 12, "十三": 13, "十四": 14, "十五": 15,
    "十六": 16, "十七": 17, "十八": 18, "十九": 19, "二十": 20,
}


def _cn_to_int(cn: str) -> int:
    cn = cn.strip()
    if cn in CN_NUM_MAP:
        return CN_NUM_MAP[cn]
    if cn.isdigit():
        return int(cn)
    n = 0
    if "十" in cn:
        parts = cn.split("十")
        tens = CN_NUM_MAP.get(parts[0], 1) if parts[0] else 1
        ones = CN_NUM_MAP.get(parts[1], 0) if len(parts) > 1 and parts[1] else 0
        n = tens * 10 + ones
    return n if n > 0 else 0


def _clean_text(text: str) -> str:
    """Remove stray pinyin annotations and clean up."""
    text = re.sub(r"[a-zA-Zāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜ]{1,6}\d?(?:\s+[a-zA-Zāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜ]{1,6}\d?)*", "", text)
    text = re.sub(r"\s{2,}", " ", text)
    return text.strip()


@dataclass
class LessonItem:
    no: int
    text: str


@dataclass
class Lesson:
    lesson_index: int
    lesson_title: str
    date: Optional[str] = None
    items: List[LessonItem] = field(default_factory=list)
    silent_items: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "lesson_index": self.lesson_index,
            "lesson_title": self.lesson_title,
            "date": self.date,
            "items": [{"no": it.no, "text": it.text} for it in self.items],
            "silent_items": self.silent_items,
        }


def parse_lines(all_lines: List[str]) -> List[Lesson]:
    """Parse ordered text lines from one or more images into Lesson objects."""
    lessons: List[Lesson] = []
    current: Optional[Lesson] = None
    global_date: Optional[str] = None

    for raw_line in all_lines:
        line = raw_line.strip()
        if not line:
            continue

        date_m = DATE_PATTERN.search(line)
        if date_m:
            global_date = f"{date_m.group(1)}-{int(date_m.group(2)):02d}-{int(date_m.group(3)):02d}"

        header_m = HEADER_PATTERN.search(line)
        if header_m:
            cn_num = header_m.group(1)
            idx = _cn_to_int(cn_num)

            title = ""
            title_m = TITLE_PATTERN.search(line)
            if title_m:
                title = f"《{title_m.group(2)}》"

            current = Lesson(
                lesson_index=idx,
                lesson_title=title,
                date=global_date,
            )
            lessons.append(current)
            continue

        if current is None:
            title_m = TITLE_PATTERN.search(line)
            if title_m:
                idx = _cn_to_int(title_m.group(1))
                title = f"《{title_m.group(2)}》"
                current = Lesson(
                    lesson_index=idx,
                    lesson_title=title,
                    date=global_date,
                )
                lessons.append(current)
            continue

        star_m = STAR_PATTERN.match(line)
        if star_m:
            silent_text = star_m.group(1).strip()
            if silent_text:
                current.silent_items.append(silent_text)
            continue

        item_m = ITEM_PATTERN.match(line)
        if item_m:
            no = int(item_m.group(1))
            text = item_m.group(2).strip()
            text = _clean_text(text)
            if text:
                current.items.append(LessonItem(no=no, text=text))
            continue

        if re.match(r"^[\u4e00-\u9fff]", line) and current and len(line) <= 30:
            cleaned = _clean_text(line)
            if cleaned and len(current.items) > 0:
                pass

    return lessons


def parse_all_images(
    image_results: List[Tuple[str, List[str]]]
) -> List[Lesson]:
    """Parse results from multiple images into lessons."""
    all_lines: List[str] = []
    for _, lines in image_results:
        all_lines.extend(lines)
    return parse_lines(all_lines)


def save_lessons(lessons: List[Lesson], output_dir: str) -> List[str]:
    """Save each lesson as a JSON file. Returns list of saved paths."""
    lesson_dir = Path(output_dir) / "lessons"
    lesson_dir.mkdir(parents=True, exist_ok=True)

    saved = []
    for lesson in lessons:
        safe_title = re.sub(r'[<>:"/\\|?*]', "_", lesson.lesson_title)
        fname = f"Lesson_{lesson.lesson_index:02d}_{safe_title}.json"
        fpath = lesson_dir / fname
        with open(fpath, "w", encoding="utf-8") as f:
            json.dump(lesson.to_dict(), f, ensure_ascii=False, indent=2)
        saved.append(str(fpath))
        logger.info("Saved %s (%d items)", fname, len(lesson.items))

    return saved
