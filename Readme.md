# Audio–Subtitle Mismatch Flagging Tool
**Planet Read · DMP 2026**

An open-source Python tool that automatically detects mismatches between spoken audio and burned-in subtitles in a video file. Designed for editors and QA teams to reduce manual scrubbing — only flagged timestamps need human review.

---

## Features

| Feature | Detail |
|---|---|
| **ASR Transcription** | OpenAI Whisper (tiny → large) with language selection |
| **Burned-in Subtitle OCR** | Tesseract with Devanagari (Hindi) & Kannada packs |
| **Smart Similarity Scoring** | Ensemble of SequenceMatcher + Token Sort Ratio + Jaccard Overlap |
| **HTML Report** | Interactive, filterable, dark-mode report with score bars |
| **Caching** | Skips re-transcription / re-OCR on re-runs |
| **Languages** | Hindi (hi), Kannada (kn), English (en), Auto-detect |

---

## Architecture

```
video.mp4
    │
    ├─► [Step 1] AudioTranscriber (Whisper ASR)
    │       └── audio_segments.json  { start, end, mid, text }
    │
    ├─► [Step 2] SubtitleExtractor (OpenCV + Tesseract OCR)
    │       └── ocr_segments.json    { start, end, mid, ocr_text }
    │
    ├─► [Step 3] MismatchDetector
    │       ├── Normalise text (NFC Unicode, strip punctuation)
    │       ├── SequenceMatcher ratio      (35%)
    │       ├── Token Sort Ratio           (35%)
    │       └── Jaccard token overlap      (30%)
    │
    └─► [Step 4] ReportGenerator → video_report.html
```

---

## Installation

### 1. System dependencies

**Ubuntu / Debian:**
```bash
sudo apt update
sudo apt install ffmpeg tesseract-ocr \
    tesseract-ocr-hin \
    tesseract-ocr-kan \
    tesseract-ocr-eng
```

**macOS (Homebrew):**
```bash
brew install ffmpeg tesseract
# Indic language packs:
brew install tesseract-lang
```

**Windows:**
- ffmpeg: https://ffmpeg.org/download.html  → add to PATH
- Tesseract: https://github.com/UB-Mannheim/tesseract/wiki  
  Install Hindi (`hin`) and Kannada (`kan`) language packs during setup.

### 2. Python dependencies

```bash
git clone https://github.com/PlanetRead/subtitle-mismatch-tool
cd subtitle-mismatch-tool
pip install -r requirements.txt
```

### 3. Verify installation

```bash
ffmpeg -version
tesseract --list-langs   # should show hin, kan
python -c "import whisper; print('Whisper OK')"
```

---

## Usage

### Basic (Hindi video):
```bash
python main.py my_video.mp4
```

### Kannada video with custom threshold:
```bash
python main.py video.mp4 --language kn --threshold 0.75
```

### High-accuracy model, custom output:
```bash
python main.py video.mp4 --model medium --output review_report.html
```

### Re-run only mismatch detection (skip expensive ASR + OCR using cache):
```bash
python main.py video.mp4 --skip-audio --skip-ocr --threshold 0.65
```

### Full options:
```
usage: main.py [-h] [--language {hi,kn,en,auto}] [--threshold THRESHOLD]
               [--output OUTPUT] [--model {tiny,base,small,medium,large}]
               [--subtitle-region SUBTITLE_REGION]
               [--skip-audio] [--skip-ocr] [--verbose]
               video

positional arguments:
  video                       Path to input video file

options:
  -l, --language              Primary language: hi/kn/en/auto (default: hi)
  -t, --threshold             Similarity threshold 0.0–1.0 (default: 0.70)
  -o, --output                HTML report output path
  -m, --model                 Whisper model size (default: small)
  --subtitle-region           Fraction of frame height for subtitle crop (default: 0.15)
  --skip-audio                Use cached audio transcription
  --skip-ocr                  Use cached OCR results
  -v, --verbose               Verbose output
```

---

## Sample Report Output

| Timestamp | Audio Text | Subtitle Text | Match Score | Status |
|---|---|---|---|---|
| 10.20s | वो कहाँ गई थी | वो कहाँ गया था | 0.610 | ⚠ REVIEW |
| 45.70s | ठीक है भाई | ठीक है भाई | 0.970 | ✓ OK |
| 155.20s | वो अभी तक नहीं आया | *(no subtitle)* | 0.000 | ✗ REVIEW |
| 105.00s | ಅವನು ಎಲ್ಲಿ ಹೋದ | ಅವನು ಎಲ್ಲಿ ಹೋದ | 0.980 | ✓ OK |

The HTML report additionally shows:
- Score distribution bar chart across all segments  
- Sub-score breakdown (sequence / token / jaccard)  
- Filter buttons (All / Review / OK)  
- Full-text search across audio and subtitle columns

---

## 🔬 Similarity Scoring

The composite score is a weighted ensemble of three metrics:

```
score = 0.35 × SequenceMatcher
      + 0.35 × TokenSortRatio      (rapidfuzz, order-insensitive)
      + 0.30 × JaccardOverlap      (vocabulary overlap)
```

**Why three metrics?**
- *SequenceMatcher* catches character-level typos (common in OCR output)
- *TokenSortRatio* handles word-order differences between ASR and OCR
- *Jaccard* handles cases where one side is a subset of the other (missing words)

Pre-processing before scoring:
- Unicode NFC normalisation (critical for Devanagari / Kannada composed characters)
- Collapse whitespace / newlines (common OCR artifacts)
- Strip sentence-ending punctuation (। ॥ ! ?)

---

## Tests

```bash
# Run all 35 tests
pytest tests/ -v

# With coverage
pytest tests/ --cov=src --cov-report=term-missing
```

Test coverage includes:
- Text normalisation (Hindi, Kannada, English)
- All three similarity metrics (edge cases: empty strings, identical, opposite)
- Composite score range and threshold classification
- Multi-segment alignment
- Report HTML structure, XSS escaping, Indic text rendering

---

## Project Structure

```
subtitle-mismatch-tool/
├── main.py                     ← CLI entry point
├── requirements.txt
├── generate_sample_report.py   ← Demo report generator
├── src/
│   ├── audio_transcriber.py    ← [Step 1] Whisper ASR
│   ├── subtitle_extractor.py   ← [Step 2] OpenCV + Tesseract OCR
│   ├── mismatch_detector.py    ← [Step 3] Similarity scoring
│   ├── report_generator.py     ← [Step 4] HTML report
│   └── utils.py                ← CLI helpers / banner
├── tests/
│   ├── test_mismatch_detector.py
│   └── test_report_generator.py
└── sample_output/
    └── sample_report.html      ← Demo output
```

---

## Tech Stack

| Component | Technology |
|---|---|
| ASR (speech-to-text) | [OpenAI Whisper](https://github.com/openai/whisper) |
| Frame extraction | [OpenCV](https://opencv.org/) + ffmpeg |
| OCR | [Tesseract](https://github.com/tesseract-ocr/tesseract) via pytesseract |
| Text similarity | [rapidfuzz](https://github.com/maxbachmann/RapidFuzz) + difflib |
| Report | Standalone HTML/CSS/JS (no external CDN required) |
| Language support | Hindi (Devanagari), Kannada, English |

---

## Contributing

Contributions are welcome! Please:
1. Fork the repo
2. Create a feature branch (`git checkout -b feature/your-feature`)
3. Add tests for new functionality
4. Run `pytest tests/ -v` — all tests must pass
5. Open a Pull Request

---

## License

MIT License — free to use, modify, and distribute.

---

*Built for [Code4GovTech DMP 2026](https://codeforgovtech.in/) · Mentors: @abinash-sketch @keerthiseelan-planetread*