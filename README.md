# Chinese Spelling (听写) Extractor + Audio Generator

A web app that extracts Chinese dictation items from worksheet photos and generates teacher-style audio files for practice.

## Features

- **OCR**: Extracts Chinese text from worksheet images using PaddleOCR
- **Lesson Parsing**: Detects lesson headers, numbered items, and starred (silent-writing) lines
- **Audio Generation**: Creates dictation-style MP3/WAV files using Microsoft Edge TTS
  - Each phrase is read 3 times with 0.6s pauses between reads
  - 3-second pause after each item
  - Slightly slower speech rate for teacher-style dictation
- **Edit before generating**: Fix any OCR mistakes in the browser before creating audio
- **Voice selection**: Female, male, or child voice options

## Prerequisites

- Python 3.9+
- ffmpeg (required by pydub for audio processing)

### Install ffmpeg

**WSL / Ubuntu:**
```bash
sudo apt update && sudo apt install -y ffmpeg
```

**Windows (with Chocolatey):**
```powershell
choco install ffmpeg
```

## Quick Start

```bash
cd /mnt/c/Users/user1/Documents/experiment/listening
bash setup.sh
source venv/bin/activate
python app.py
```

Then open **http://localhost:9000** in your browser.

## Workflow

1. **Upload** worksheet photos (drag-and-drop or click to browse)
2. **Extract** — click "Extract Lessons" to run OCR and parse into structured lessons
3. **Review / Edit** — fix any OCR errors using the Edit button on each lesson card
4. **Generate Audio** — pick a voice, format, and rate, then generate audio per-lesson or all at once
5. **Download** — play inline or download the MP3/WAV files

## Output Structure

```
output/
├── lessons/
│   ├── Lesson_01_《一起看电视》.json
│   ├── Lesson_02_《我们是兄弟姐妹》.json
│   └── ...
└── audio/
    ├── Lesson_01_《一起看电视》.mp3
    ├── Lesson_02_《我们是兄弟姐妹》.mp3
    └── ...
```

### JSON format

```json
{
  "lesson_index": 1,
  "lesson_title": "《一起看电视》",
  "date": "2025-01-15",
  "items": [
    {"no": 1, "text": "国内外"},
    {"no": 2, "text": "完整"},
    {"no": 3, "text": "语文"}
  ],
  "silent_items": [
    "今天的天气非常好。"
  ]
}
```

- `items` — phrases read aloud in the audio
- `silent_items` — starred lines for silent writing (NOT read in audio)

## Troubleshooting

- **OCR quality**: Ensure images are clear and well-lit. Crop tightly if possible.
- **ffmpeg not found**: Install ffmpeg (see Prerequisites above).
- **PaddleOCR model download**: On first run, PaddleOCR downloads models (~100MB). Ensure internet access.
- **Edge TTS errors**: edge-tts requires internet access to call Microsoft's TTS service.
