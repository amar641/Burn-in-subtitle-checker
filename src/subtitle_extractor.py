"""
Module 2: Subtitle Extraction (Mid-Point Milestone)
Captures frames at audio segment midpoints and runs Tesseract OCR on the
subtitle region (bottom 15% of frame). Supports Hindi (Devanagari) and Kannada.
"""

import os
import tempfile
from typing import List, Dict
import subprocess


class SubtitleExtractor:
    """
    For each audio segment, captures a video frame at the segment midpoint,
    crops the subtitle region (bottom N% of frame), and runs OCR via Tesseract.

    Returned list has one dict per segment:
      {
        "start":    float,
        "end":      float,
        "mid":      float,
        "ocr_text": str
      }
    """

    # Tesseract language codes for Indic scripts
    TESSERACT_LANG_MAP = {
        "hi":   "hin",    # Hindi (Devanagari)
        "kn":   "kan",    # Kannada
        "en":   "eng",    # English
        "auto": "hin+kan+eng",  # multi-language fallback
    }

    def __init__(
        self,
        subtitle_region: float = 0.15,
        language: str = "hi",
        verbose: bool = False
    ):
        self.subtitle_region = subtitle_region
        self.tess_lang = self.TESSERACT_LANG_MAP.get(language, "hin+eng")
        self.verbose = verbose
        self._check_dependencies()

    def _check_dependencies(self):
        """Verify that OpenCV and Tesseract are available."""
        try:
            import cv2  # noqa: F401
        except ImportError:
            raise RuntimeError(
                "opencv-python is not installed.\n"
                "Run: pip install opencv-python"
            )
        try:
            import pytesseract  # noqa: F401
        except ImportError:
            raise RuntimeError(
                "pytesseract is not installed.\n"
                "Run: pip install pytesseract"
            )

    def _capture_frame(self, video_path: str, timestamp: float):
        """
        Use ffmpeg to extract a single frame at `timestamp` seconds.
        Returns the frame as a numpy array (BGR).
        """
        import cv2
        import numpy as np

        tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        tmp.close()

        cmd = [
            "ffmpeg", "-y",
            "-ss", str(timestamp),
            "-i", video_path,
            "-frames:v", "1",
            "-q:v", "2",
            tmp.name,
        ]
        subprocess.run(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL if not self.verbose else None
        )

        frame = cv2.imread(tmp.name)
        os.unlink(tmp.name)
        return frame

    def _preprocess_for_ocr(self, crop):
        """
        Preprocess the subtitle crop for better OCR accuracy on Indic scripts:
        - Convert to grayscale
        - Upscale (Tesseract works better at higher DPI)
        - Apply adaptive thresholding to handle varying backgrounds
        """
        import cv2

        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)

        # Upscale 2x for better Tesseract accuracy on small text
        h, w = gray.shape
        gray = cv2.resize(gray, (w * 2, h * 2), interpolation=cv2.INTER_CUBIC)

        # Bilateral filter to reduce noise while preserving edges
        gray = cv2.bilateralFilter(gray, 9, 75, 75)

        # Adaptive threshold works well for subtitle text on varied backgrounds
        thresh = cv2.adaptiveThreshold(
            gray, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            31, 10
        )
        return thresh

    def _run_ocr(self, preprocessed_img) -> str:
        """Run Tesseract OCR on a preprocessed image crop."""
        import pytesseract

        # PSM 6: Assume a uniform block of text (good for subtitle lines)
        custom_config = f"--oem 3 --psm 6 -l {self.tess_lang}"

        try:
            text = pytesseract.image_to_string(preprocessed_img, config=custom_config)
            return text.strip()
        except pytesseract.TesseractError as e:
            if self.verbose:
                print(f"    ⚠ Tesseract error: {e}")
            return ""

    def extract(self, video_path: str, audio_segments: List[Dict]) -> List[Dict]:
        """
        For every audio segment, capture a frame at the midpoint timestamp,
        crop the subtitle region, run OCR, and return results.

        Args:
            video_path:      Path to the video file.
            audio_segments:  List of dicts from AudioTranscriber.transcribe().

        Returns:
            List of dicts with keys: start, end, mid, ocr_text
        """
        import cv2

        # Open video to get dimensions
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise RuntimeError(f"Cannot open video: {video_path}")
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        width  = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        cap.release()

        subtitle_top = int(height * (1.0 - self.subtitle_region))

        if self.verbose:
            print(f"    Video size: {width}×{height}, subtitle region: y>{subtitle_top}")
            print(f"    Tesseract language pack: {self.tess_lang}")

        results = []
        total = len(audio_segments)

        for idx, seg in enumerate(audio_segments):
            ts = seg["mid"]
            if self.verbose or (idx % 10 == 0):
                print(f"    [{idx+1}/{total}] Extracting frame at {ts:.2f}s…")

            frame = self._capture_frame(video_path, ts)

            if frame is None:
                ocr_text = ""
                if self.verbose:
                    print(f"    ⚠ Could not read frame at {ts:.2f}s")
            else:
                crop = frame[subtitle_top:height, 0:width]
                processed = self._preprocess_for_ocr(crop)
                ocr_text = self._run_ocr(processed)

            results.append({
                "start":    seg["start"],
                "end":      seg["end"],
                "mid":      ts,
                "ocr_text": ocr_text,
            })

        return results