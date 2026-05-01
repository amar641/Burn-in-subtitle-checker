#!/usr/bin/env python3
"""
Audio-Subtitle Mismatch Flagging Tool
Planet Read | DMP 2026
"""

import argparse
import sys
import os
from src.audio_transcriber import AudioTranscriber
from src.subtitle_extractor import SubtitleExtractor
from src.mismatch_detector import MismatchDetector
from src.report_generator import ReportGenerator
from src.utils import print_banner, print_step, print_success, print_error


def parse_args():
    parser = argparse.ArgumentParser(
        description="Detect mismatches between audio dialogue and burned-in subtitles in a video.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py video.mp4
  python main.py video.mp4 --language hi --threshold 0.75
  python main.py video.mp4 --output report.html --model medium
  python main.py video.mp4 --subtitle-region 0.15 --language kn
        """
    )
    parser.add_argument("video", help="Path to input video file")
    parser.add_argument("--language", "-l", default="hi",
                        choices=["hi", "kn", "en", "auto"],
                        help="Primary language for ASR and OCR (hi=Hindi, kn=Kannada, en=English, auto=detect). Default: hi")
    parser.add_argument("--threshold", "-t", type=float, default=0.70,
                        help="Similarity threshold below which segments are flagged (0.0–1.0). Default: 0.70")
    parser.add_argument("--output", "-o", default=None,
                        help="Path for the HTML report output. Default: <video_name>_report.html")
    parser.add_argument("--model", "-m", default="small",
                        choices=["tiny", "base", "small", "medium", "large"],
                        help="Whisper model size. Larger = more accurate but slower. Default: small")
    parser.add_argument("--subtitle-region", type=float, default=0.15,
                        help="Fraction of frame height to use as subtitle region from bottom. Default: 0.15")
    parser.add_argument("--skip-audio", action="store_true",
                        help="Skip audio transcription, load from cached JSON if available")
    parser.add_argument("--skip-ocr", action="store_true",
                        help="Skip OCR extraction, load from cached JSON if available")
    parser.add_argument("--verbose", "-v", action="store_true",
                        help="Verbose output")
    return parser.parse_args()


def main():
    print_banner()
    args = parse_args()

    # Validate input
    if not os.path.exists(args.video):
        print_error(f"Video file not found: {args.video}")
        sys.exit(1)

    video_name = os.path.splitext(os.path.basename(args.video))[0]
    output_path = args.output or f"{video_name}_report.html"
    cache_dir = f".cache_{video_name}"
    os.makedirs(cache_dir, exist_ok=True)

    audio_cache = os.path.join(cache_dir, "audio_segments.json")
    ocr_cache = os.path.join(cache_dir, "ocr_segments.json")

    # ── Step 1: Audio Transcription ──────────────────────────────────────────
    print_step(1, "Audio Transcription (Whisper ASR)")
    if args.skip_audio and os.path.exists(audio_cache):
        print(f"  ↳ Loading cached transcription from {audio_cache}")
        import json
        with open(audio_cache) as f:
            audio_segments = json.load(f)
    else:
        transcriber = AudioTranscriber(model_size=args.model, language=args.language, verbose=args.verbose)
        audio_segments = transcriber.transcribe(args.video)
        import json
        with open(audio_cache, "w", encoding="utf-8") as f:
            json.dump(audio_segments, f, ensure_ascii=False, indent=2)
    print_success(f"  ↳ {len(audio_segments)} audio segments extracted")

    # ── Step 2: Subtitle Extraction (OCR) ────────────────────────────────────
    print_step(2, "Subtitle Extraction (OCR via Tesseract)")
    if args.skip_ocr and os.path.exists(ocr_cache):
        print(f"  ↳ Loading cached OCR from {ocr_cache}")
        import json
        with open(ocr_cache) as f:
            ocr_segments = json.load(f)
    else:
        extractor = SubtitleExtractor(
            subtitle_region=args.subtitle_region,
            language=args.language,
            verbose=args.verbose
        )
        ocr_segments = extractor.extract(args.video, audio_segments)
        import json
        with open(ocr_cache, "w", encoding="utf-8") as f:
            json.dump(ocr_segments, f, ensure_ascii=False, indent=2)
    print_success(f"  ↳ {len(ocr_segments)} subtitle frames extracted")

    # ── Step 3: Mismatch Detection ────────────────────────────────────────────
    print_step(3, "Mismatch Detection & Scoring")
    detector = MismatchDetector(threshold=args.threshold)
    results = detector.compare(audio_segments, ocr_segments)
    flagged = [r for r in results if r["status"] == "REVIEW"]
    print_success(f"  ↳ {len(flagged)} segments flagged for review out of {len(results)} total")

    # ── Step 4: Report Generation ─────────────────────────────────────────────
    print_step(4, "Generating HTML Report")
    generator = ReportGenerator()
    generator.generate(
        results=results,
        output_path=output_path,
        video_name=video_name,
        threshold=args.threshold,
        language=args.language
    )
    print_success(f"  ↳ Report saved to: {output_path}")

    print(f"\n{'─'*60}")
    print(f"  ✅  Done! Open {output_path} in your browser.")
    print(f"{'─'*60}\n")


if __name__ == "__main__":
    main()