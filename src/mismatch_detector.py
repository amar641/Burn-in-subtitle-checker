"""
Module 3: Mismatch Detection
Compares audio transcription against OCR subtitle text using multiple
similarity metrics and flags segments below a configurable threshold.
"""

import re
import unicodedata
from typing import List, Dict, Tuple


class MismatchDetector:
    """
    Compares pairs of (audio_text, ocr_text) and produces a similarity score
    in [0.0, 1.0]. Segments below `threshold` are flagged as "REVIEW".

    Scoring strategy (weighted ensemble):
      - SequenceMatcher ratio        (35%) — character-level edit distance
      - Token sort ratio via rapidfuzz (35%) — word-order-insensitive match
      - Jaccard token overlap        (30%) — vocabulary overlap

    Falls back gracefully if rapidfuzz is not installed (uses difflib only).
    """

    def __init__(self, threshold: float = 0.70):
        if not 0.0 <= threshold <= 1.0:
            raise ValueError("threshold must be between 0.0 and 1.0")
        self.threshold = threshold
        self._has_rapidfuzz = self._check_rapidfuzz()

    def _check_rapidfuzz(self) -> bool:
        try:
            import rapidfuzz  # noqa: F401
            return True
        except ImportError:
            return False

    # ── Text Normalisation ────────────────────────────────────────────────────

    def _normalise(self, text: str) -> str:
        """
        Unicode-normalise and clean text for comparison.
        Handles Devanagari, Kannada, and Latin scripts uniformly.
        """
        if not text:
            return ""
        # NFC normalisation keeps composed Indic characters consistent
        text = unicodedata.normalize("NFC", text)
        # Collapse whitespace / newlines from OCR
        text = re.sub(r"\s+", " ", text).strip()
        # Remove punctuation that doesn't affect meaning
        text = re.sub(r"[।|॥!?,.'\"-]", "", text)
        return text

    def _tokenise(self, text: str) -> List[str]:
        """Split on whitespace, filter empty tokens."""
        return [t for t in text.split() if t]

    # ── Individual Similarity Metrics ─────────────────────────────────────────

    def _sequence_ratio(self, a: str, b: str) -> float:
        """Character-level SequenceMatcher ratio (difflib)."""
        from difflib import SequenceMatcher
        if not a and not b:
            return 1.0
        if not a or not b:
            return 0.0
        return SequenceMatcher(None, a, b).ratio()

    def _token_sort_ratio(self, a: str, b: str) -> float:
        """
        Token sort ratio: sort tokens alphabetically before comparing,
        making it robust to word-order differences between ASR and OCR.
        Uses rapidfuzz if available, else falls back to SequenceMatcher.
        """
        if not a and not b:
            return 1.0
        if not a or not b:
            return 0.0

        a_sorted = " ".join(sorted(self._tokenise(a)))
        b_sorted = " ".join(sorted(self._tokenise(b)))

        if self._has_rapidfuzz:
            from rapidfuzz import fuzz
            return fuzz.token_sort_ratio(a_sorted, b_sorted) / 100.0
        else:
            from difflib import SequenceMatcher
            return SequenceMatcher(None, a_sorted, b_sorted).ratio()

    def _jaccard_overlap(self, a: str, b: str) -> float:
        """
        Jaccard index over token sets.
        Good for catching cases where one side is a subset of the other.
        """
        tokens_a = set(self._tokenise(a))
        tokens_b = set(self._tokenise(b))
        if not tokens_a and not tokens_b:
            return 1.0
        if not tokens_a or not tokens_b:
            return 0.0
        intersection = tokens_a & tokens_b
        union = tokens_a | tokens_b
        return len(intersection) / len(union)

    # ── Composite Score ────────────────────────────────────────────────────────

    def _score(self, audio_text: str, ocr_text: str) -> Tuple[float, Dict]:
        """
        Compute composite similarity score and individual sub-scores.

        Returns: (composite_score, breakdown_dict)
        """
        a = self._normalise(audio_text)
        b = self._normalise(ocr_text)

        seq   = self._sequence_ratio(a, b)
        token = self._token_sort_ratio(a, b)
        jacc  = self._jaccard_overlap(a, b)

        composite = (0.35 * seq) + (0.35 * token) + (0.30 * jacc)

        return round(composite, 4), {
            "sequence_ratio":   round(seq,   4),
            "token_sort_ratio": round(token, 4),
            "jaccard_overlap":  round(jacc,  4),
        }

    # ── Main API ──────────────────────────────────────────────────────────────

    def compare(
        self,
        audio_segments: List[Dict],
        ocr_segments: List[Dict]
    ) -> List[Dict]:
        """
        Compare audio segments against OCR segments.

        Both lists must be aligned (same length, same order, matching timestamps).
        Alignment is done by matching on the 'mid' timestamp.

        Returns a list of result dicts:
          {
            "timestamp":   float,   # midpoint in seconds
            "start":       float,
            "end":         float,
            "audio_text":  str,
            "ocr_text":    str,
            "score":       float,   # composite similarity 0–1
            "status":      str,     # "OK" or "REVIEW"
            "breakdown":   dict,    # sub-scores for transparency
          }
        """
        # Build lookup by mid-timestamp for OCR segments
        ocr_by_mid = {seg["mid"]: seg for seg in ocr_segments}

        results = []
        for aseg in audio_segments:
            mid = aseg["mid"]

            # Find best matching OCR segment (exact mid match, else nearest)
            oseg = ocr_by_mid.get(mid)
            if oseg is None:
                # Find closest OCR segment by timestamp
                if ocr_segments:
                    oseg = min(ocr_segments, key=lambda s: abs(s["mid"] - mid))
                else:
                    oseg = {"ocr_text": "", "start": aseg["start"], "end": aseg["end"]}

            audio_text = aseg.get("text", "").strip()
            ocr_text   = oseg.get("ocr_text", "").strip()

            # Handle edge case: both empty → match; one empty → flag
            if not audio_text and not ocr_text:
                score, breakdown = 1.0, {}
            elif not audio_text or not ocr_text:
                score, breakdown = 0.0, {
                    "sequence_ratio": 0.0,
                    "token_sort_ratio": 0.0,
                    "jaccard_overlap": 0.0
                }
            else:
                score, breakdown = self._score(audio_text, ocr_text)

            status = "OK" if score >= self.threshold else "REVIEW"

            results.append({
                "timestamp":  mid,
                "start":      aseg["start"],
                "end":        aseg["end"],
                "audio_text": audio_text,
                "ocr_text":   ocr_text,
                "score":      score,
                "status":     status,
                "breakdown":  breakdown,
            })

        return results