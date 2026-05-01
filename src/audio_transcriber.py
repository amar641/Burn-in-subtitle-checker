"""
Module 1: Audio Transcription
Uses OpenAI Whisper to transcribe the audio track of a video into timed segments.
"""

import os
import subprocess
import tempfile
from typing import List, Dict, Optional


class AudioTranscriber:
    """
    Extracts and transcribes audio from a video file using OpenAI Whisper.

    Each returned segment is a dict:
      {
        "start": float,       # start time in seconds
        "end":   float,       # end time in seconds
        "mid":   float,       # midpoint timestamp (used for frame capture)
        "text":  str          # transcribed text
      }
    """

    LANG_MAP = {
        "hi": "hi",
        "kn": "kn",
        "en": "en",
        "auto": None,         # Whisper auto-detect
    }

    def __init__(self, model_size: str = "small", language: str = "hi", verbose: bool = False):
        self.model_size = model_size
        self.language = self.LANG_MAP.get(language, "hi")
        self.verbose = verbose
        self._model = None  # lazy-load

    def _load_model(self):
        if self._model is None:
            try:
                import whisper
            except ImportError:
                raise RuntimeError(
                    "openai-whisper is not installed.\n"
                    "Run: pip install openai-whisper"
                )
            if self.verbose:
                print(f"    Loading Whisper model '{self.model_size}'…")
            self._model = whisper.load_model(self.model_size)
        return self._model

    def _extract_audio(self, video_path: str) -> str:
        """Extract audio track to a temporary WAV file using ffmpeg."""
        tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        tmp.close()
        cmd = [
            "ffmpeg", "-y",
            "-i", video_path,
            "-ac", "1",          # mono
            "-ar", "16000",      # 16kHz required by Whisper
            "-vn",               # no video
            tmp.name,
        ]
        result = subprocess.run(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL if not self.verbose else None
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"ffmpeg failed to extract audio from '{video_path}'.\n"
                "Make sure ffmpeg is installed: https://ffmpeg.org/download.html"
            )
        return tmp.name

    def transcribe(self, video_path: str) -> List[Dict]:
        """
        Transcribe the audio of a video file.

        Returns a list of segment dicts with keys:
          start, end, mid, text
        """
        model = self._load_model()

        if self.verbose:
            print(f"    Extracting audio from '{video_path}'…")
        audio_path = self._extract_audio(video_path)

        try:
            if self.verbose:
                print(f"    Running Whisper transcription (language={self.language or 'auto'})…")

            options = {
                "task": "transcribe",
                "verbose": self.verbose,
                "word_timestamps": False,
            }
            if self.language:
                options["language"] = self.language

            result = model.transcribe(audio_path, **options)
        finally:
            os.unlink(audio_path)

        segments = []
        for seg in result.get("segments", []):
            start = float(seg["start"])
            end = float(seg["end"])
            text = seg["text"].strip()
            if not text:
                continue
            segments.append({
                "start": round(start, 2),
                "end":   round(end, 2),
                "mid":   round((start + end) / 2, 2),
                "text":  text,
            })

        return segments