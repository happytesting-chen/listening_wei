"""
Audio generator: produces teacher-dictation-style MP3/WAV for each lesson
using edge-tts and pydub.
"""

import asyncio
import logging
import os
import re
import tempfile
from pathlib import Path
from typing import List

import edge_tts
from pydub import AudioSegment

from lesson_parser import Lesson

logger = logging.getLogger(__name__)

DEFAULT_VOICE = "zh-CN-XiaoxiaoNeural"
DEFAULT_RATE = "-15%"
REPEATS = 3
PAUSE_BETWEEN_READS_MS = 600
PAUSE_AFTER_ITEM_MS = 3000


async def _synthesize_text(
    text: str, voice: str, rate: str
) -> AudioSegment:
    """Use edge-tts to synthesize a single text phrase and return an AudioSegment."""
    communicate = edge_tts.Communicate(text, voice, rate=rate)

    audio_bytes = b""
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_bytes += chunk["data"]

    if not audio_bytes:
        logger.warning("No audio data returned for: %s", text)
        return AudioSegment.silent(duration=500)

    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
        tmp.write(audio_bytes)
        tmp_path = tmp.name

    try:
        segment = AudioSegment.from_file(tmp_path, format="mp3")
    finally:
        os.unlink(tmp_path)

    return segment


def _run_async(coro):
    """Run an async coroutine, handling event loop creation."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop and loop.is_running():
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as pool:
            return pool.submit(asyncio.run, coro).result()
    else:
        return asyncio.run(coro)


async def _build_lesson_audio(
    lesson: Lesson, voice: str, rate: str
) -> AudioSegment:
    """Build the full audio for a lesson in dictation style."""
    silence_between = AudioSegment.silent(duration=PAUSE_BETWEEN_READS_MS)
    silence_after = AudioSegment.silent(duration=PAUSE_AFTER_ITEM_MS)

    combined = AudioSegment.empty()

    for item in lesson.items:
        logger.info(
            "  Synthesizing item %d: %s", item.no, item.text
        )
        phrase_audio = await _synthesize_text(item.text, voice, rate)

        for i in range(REPEATS):
            combined += phrase_audio
            if i < REPEATS - 1:
                combined += silence_between

        combined += silence_after

    return combined


def generate_lesson_audio(
    lesson: Lesson,
    output_dir: str,
    voice: str = DEFAULT_VOICE,
    rate: str = DEFAULT_RATE,
    fmt: str = "mp3",
) -> str:
    """Generate audio file for a single lesson. Returns output file path."""
    audio_dir = Path(output_dir) / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    safe_title = re.sub(r'[<>:"/\\|?*]', "_", lesson.lesson_title)
    fname = f"Lesson_{lesson.lesson_index:02d}_{safe_title}.{fmt}"
    fpath = audio_dir / fname

    if not lesson.items:
        logger.warning(
            "Lesson %d has no items, skipping audio.", lesson.lesson_index
        )
        return ""

    logger.info(
        "Generating audio for Lesson %d %s (%d items)",
        lesson.lesson_index,
        lesson.lesson_title,
        len(lesson.items),
    )

    combined = _run_async(
        _build_lesson_audio(lesson, voice, rate)
    )

    export_format = "mp3" if fmt == "mp3" else "wav"
    combined.export(str(fpath), format=export_format)
    logger.info("Saved audio: %s", fpath)

    return str(fpath)


def generate_all_audio(
    lessons: List[Lesson],
    output_dir: str,
    voice: str = DEFAULT_VOICE,
    rate: str = DEFAULT_RATE,
    fmt: str = "mp3",
) -> List[str]:
    """Generate audio for all lessons. Returns list of output file paths."""
    paths = []
    for lesson in lessons:
        p = generate_lesson_audio(lesson, output_dir, voice, rate, fmt)
        if p:
            paths.append(p)
    return paths
