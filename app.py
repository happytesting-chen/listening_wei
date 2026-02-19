#!/usr/bin/env python3
"""
Flask web app for the Chinese Spelling (听写) Extractor + Audio Generator.
"""

import json
import logging
import os
import re
import shutil
import uuid
from pathlib import Path

from flask import (
    Flask,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)

from ocr_extractor import extract_all_images
from lesson_parser import parse_all_images, save_lessons, Lesson, LessonItem
from audio_generator import generate_lesson_audio, DEFAULT_VOICE

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50 MB

BASE_DIR = Path(__file__).parent.resolve()
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "output"
UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".tiff"}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("app")

VOICE_MAP = {
    "zh-CN-XiaoxiaoNeural": "Xiaoxiao (Female)",
    "zh-CN-YunxiNeural": "Yunxi (Male)",
    "zh-CN-XiaoyiNeural": "Xiaoyi (Child)",
}


@app.route("/")
def index():
    lessons_dir = OUTPUT_DIR / "lessons"
    audio_dir = OUTPUT_DIR / "audio"
    lessons = []
    if lessons_dir.exists():
        for jf in sorted(lessons_dir.glob("*.json")):
            with open(jf, "r", encoding="utf-8") as f:
                data = json.load(f)
            safe_title = re.sub(r'[<>:"/\\|?*]', "_", data.get("lesson_title", ""))
            audio_mp3 = audio_dir / f"Lesson_{data['lesson_index']:02d}_{safe_title}.mp3"
            audio_wav = audio_dir / f"Lesson_{data['lesson_index']:02d}_{safe_title}.wav"
            has_audio = audio_mp3.exists() or audio_wav.exists()
            audio_name = audio_mp3.name if audio_mp3.exists() else (audio_wav.name if audio_wav.exists() else "")
            lessons.append({
                **data,
                "json_file": jf.name,
                "has_audio": has_audio,
                "audio_file": audio_name,
            })

    uploaded = []
    if UPLOAD_DIR.exists():
        uploaded = sorted(
            f.name for f in UPLOAD_DIR.iterdir()
            if f.suffix.lower() in ALLOWED_EXT
        )

    return render_template(
        "index.html",
        lessons=lessons,
        uploaded=uploaded,
        voices=VOICE_MAP,
    )


@app.route("/upload", methods=["POST"])
def upload():
    files = request.files.getlist("images")
    count = 0
    for f in files:
        if f and f.filename:
            ext = Path(f.filename).suffix.lower()
            if ext in ALLOWED_EXT:
                safe_name = f"{uuid.uuid4().hex[:8]}_{f.filename}"
                safe_name = re.sub(r'[<>:"/\\|?*]', "_", safe_name)
                f.save(str(UPLOAD_DIR / safe_name))
                count += 1
    return jsonify({"ok": True, "uploaded": count})


@app.route("/clear-uploads", methods=["POST"])
def clear_uploads():
    if UPLOAD_DIR.exists():
        shutil.rmtree(UPLOAD_DIR)
        UPLOAD_DIR.mkdir(exist_ok=True)
    return jsonify({"ok": True})


@app.route("/extract", methods=["POST"])
def extract():
    """Run OCR + parsing on uploaded images, save JSON."""
    if not any(UPLOAD_DIR.iterdir()):
        return jsonify({"ok": False, "error": "No images uploaded."}), 400

    image_results = extract_all_images(str(UPLOAD_DIR))
    if not image_results:
        return jsonify({"ok": False, "error": "OCR returned no results."}), 400

    lessons = parse_all_images(image_results)
    if not lessons:
        return jsonify({"ok": False, "error": "No lessons detected."}), 400

    saved = save_lessons(lessons, str(OUTPUT_DIR))

    result = []
    for lesson in lessons:
        result.append(lesson.to_dict())

    return jsonify({"ok": True, "lessons": result, "files_saved": len(saved)})


@app.route("/generate-audio", methods=["POST"])
def generate_audio():
    """Generate audio for a specific lesson from its JSON file."""
    data = request.get_json(silent=True) or {}
    json_file = data.get("json_file", "")
    voice = data.get("voice", DEFAULT_VOICE)
    fmt = data.get("format", "mp3")
    rate = data.get("rate", "-15%")

    jpath = OUTPUT_DIR / "lessons" / json_file
    if not jpath.exists():
        return jsonify({"ok": False, "error": "Lesson JSON not found."}), 404

    with open(jpath, "r", encoding="utf-8") as f:
        ldata = json.load(f)

    lesson = Lesson(
        lesson_index=ldata["lesson_index"],
        lesson_title=ldata["lesson_title"],
        date=ldata.get("date"),
        items=[LessonItem(no=it["no"], text=it["text"]) for it in ldata.get("items", [])],
        silent_items=ldata.get("silent_items", []),
    )

    path = generate_lesson_audio(lesson, str(OUTPUT_DIR), voice=voice, rate=rate, fmt=fmt)
    if not path:
        return jsonify({"ok": False, "error": "No items to generate audio for."}), 400

    return jsonify({"ok": True, "audio_file": Path(path).name})


@app.route("/generate-all-audio", methods=["POST"])
def generate_all():
    """Generate audio for all lessons."""
    data = request.get_json(silent=True) or {}
    voice = data.get("voice", DEFAULT_VOICE)
    fmt = data.get("format", "mp3")
    rate = data.get("rate", "-15%")

    lessons_dir = OUTPUT_DIR / "lessons"
    if not lessons_dir.exists():
        return jsonify({"ok": False, "error": "No lessons found. Run extraction first."}), 400

    generated = []
    for jf in sorted(lessons_dir.glob("*.json")):
        with open(jf, "r", encoding="utf-8") as f:
            ldata = json.load(f)
        lesson = Lesson(
            lesson_index=ldata["lesson_index"],
            lesson_title=ldata["lesson_title"],
            date=ldata.get("date"),
            items=[LessonItem(no=it["no"], text=it["text"]) for it in ldata.get("items", [])],
            silent_items=ldata.get("silent_items", []),
        )
        path = generate_lesson_audio(lesson, str(OUTPUT_DIR), voice=voice, rate=rate, fmt=fmt)
        if path:
            generated.append(Path(path).name)

    return jsonify({"ok": True, "generated": generated, "count": len(generated)})


@app.route("/audio/<filename>")
def serve_audio(filename):
    audio_dir = OUTPUT_DIR / "audio"
    fpath = audio_dir / filename
    if not fpath.exists():
        return "Not found", 404
    return send_file(str(fpath))


@app.route("/lesson-json/<filename>")
def serve_lesson_json(filename):
    jpath = OUTPUT_DIR / "lessons" / filename
    if not jpath.exists():
        return "Not found", 404
    with open(jpath, "r", encoding="utf-8") as f:
        data = json.load(f)
    return jsonify(data)


@app.route("/update-lesson", methods=["POST"])
def update_lesson():
    """Update lesson items (edit text, delete items) and re-save JSON."""
    data = request.get_json(silent=True) or {}
    json_file = data.get("json_file", "")
    items = data.get("items", [])

    jpath = OUTPUT_DIR / "lessons" / json_file
    if not jpath.exists():
        return jsonify({"ok": False, "error": "Lesson not found."}), 404

    with open(jpath, "r", encoding="utf-8") as f:
        ldata = json.load(f)

    ldata["items"] = items
    with open(jpath, "w", encoding="utf-8") as f:
        json.dump(ldata, f, ensure_ascii=False, indent=2)

    return jsonify({"ok": True})


if __name__ == "__main__":
    print("\n  听写 Web App running at: http://localhost:9000\n")
    app.run(host="0.0.0.0", port=9000, debug=True)
