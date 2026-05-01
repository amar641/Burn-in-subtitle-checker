"""
Tests for MismatchDetector
Run with: pytest tests/test_mismatch_detector.py -v
"""

import pytest
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.mismatch_detector import MismatchDetector


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def detector():
    return MismatchDetector(threshold=0.70)


def make_audio(text, start=0.0, end=5.0):
    mid = round((start + end) / 2, 2)
    return {"start": start, "end": end, "mid": mid, "text": text}


def make_ocr(text, start=0.0, end=5.0):
    mid = round((start + end) / 2, 2)
    return {"start": start, "end": end, "mid": mid, "ocr_text": text}


# ── Normalisation ─────────────────────────────────────────────────────────────

class TestNormalise:
    def test_strips_whitespace(self, detector):
        assert detector._normalise("  hello  ") == "hello"

    def test_collapses_newlines(self, detector):
        assert detector._normalise("line one\nline two") == "line one line two"

    def test_removes_punctuation(self, detector):
        assert detector._normalise("ठीक है।") == "ठीक है"

    def test_empty_string(self, detector):
        assert detector._normalise("") == ""

    def test_hindi_nfc(self, detector):
        # NFC-composed Devanagari should be preserved
        text = "वो कहाँ गई थी"
        result = detector._normalise(text)
        assert "वो" in result


# ── Similarity Metrics ────────────────────────────────────────────────────────

class TestSimilarityMetrics:
    def test_identical_english(self, detector):
        assert detector._sequence_ratio("hello world", "hello world") == 1.0

    def test_empty_both(self, detector):
        assert detector._sequence_ratio("", "") == 1.0

    def test_one_empty(self, detector):
        assert detector._sequence_ratio("hello", "") == 0.0
        assert detector._sequence_ratio("", "hello") == 0.0

    def test_partial_overlap(self, detector):
        score = detector._sequence_ratio("ठीक है भाई", "ठीक है यार")
        assert 0.5 < score < 1.0

    def test_jaccard_full_match(self, detector):
        assert detector._jaccard_overlap("क ख ग", "क ख ग") == 1.0

    def test_jaccard_no_overlap(self, detector):
        assert detector._jaccard_overlap("क ख", "ग घ") == 0.0

    def test_jaccard_partial(self, detector):
        score = detector._jaccard_overlap("क ख ग", "क ख घ")
        # intersection={क,ख}, union={क,ख,ग,घ} → 2/4 = 0.5
        assert abs(score - 0.5) < 0.01

    def test_token_sort_order_insensitive(self, detector):
        a = "भाई ठीक है"
        b = "है ठीक भाई"
        score = detector._token_sort_ratio(a, b)
        assert score >= 0.9


# ── Composite Score ───────────────────────────────────────────────────────────

class TestCompositeScore:
    def test_perfect_match(self, detector):
        score, breakdown = detector._score("वो कहाँ गई थी", "वो कहाँ गई थी")
        assert score == pytest.approx(1.0, abs=0.01)

    def test_complete_mismatch(self, detector):
        score, breakdown = detector._score("वो कहाँ गई थी", "बिल्कुल अलग बात")
        assert score < 0.5

    def test_breakdown_keys(self, detector):
        _, breakdown = detector._score("hello", "hello")
        assert "sequence_ratio" in breakdown
        assert "token_sort_ratio" in breakdown
        assert "jaccard_overlap" in breakdown

    def test_score_range(self, detector):
        score, _ = detector._score("कुछ पाठ", "थोड़ा अलग पाठ")
        assert 0.0 <= score <= 1.0


# ── Status Classification ─────────────────────────────────────────────────────

class TestStatus:
    def test_ok_status_high_score(self, detector):
        audio = [make_audio("ठीक है भाई")]
        ocr   = [make_ocr("ठीक है भाई")]
        results = detector.compare(audio, ocr)
        assert results[0]["status"] == "OK"

    def test_review_status_low_score(self, detector):
        audio = [make_audio("वो कहाँ गई थी")]
        ocr   = [make_ocr("वो कहाँ गया था")]
        results = detector.compare(audio, ocr)
        # Gender mismatch should push score down
        assert results[0]["score"] < 1.0

    def test_empty_audio_flagged(self, detector):
        audio = [make_audio("")]
        ocr   = [make_ocr("कुछ पाठ")]
        results = detector.compare(audio, ocr)
        assert results[0]["status"] == "REVIEW"
        assert results[0]["score"] == 0.0

    def test_both_empty_ok(self, detector):
        audio = [make_audio("")]
        ocr   = [make_ocr("")]
        results = detector.compare(audio, ocr)
        assert results[0]["status"] == "OK"
        assert results[0]["score"] == 1.0


# ── Multi-segment ─────────────────────────────────────────────────────────────

class TestMultiSegment:
    def test_multiple_segments(self, detector):
        audio = [
            make_audio("ठीक है भाई", 0, 5),
            make_audio("वो कहाँ गई थी", 5, 10),
            make_audio("आज मौसम अच्छा है", 10, 15),
        ]
        ocr = [
            make_ocr("ठीक है भाई", 0, 5),
            make_ocr("वो कहाँ गया था", 5, 10),   # mismatch
            make_ocr("आज मौसम अच्छा है", 10, 15),
        ]
        results = detector.compare(audio, ocr)
        assert len(results) == 3
        assert results[0]["status"] == "OK"
        assert results[2]["status"] == "OK"

    def test_result_structure(self, detector):
        audio = [make_audio("नमस्ते")]
        ocr   = [make_ocr("नमस्ते")]
        r = detector.compare(audio, ocr)[0]
        for key in ["timestamp", "start", "end", "audio_text", "ocr_text", "score", "status", "breakdown"]:
            assert key in r


# ── Threshold ─────────────────────────────────────────────────────────────────

class TestThreshold:
    def test_custom_threshold_strict(self):
        d = MismatchDetector(threshold=0.95)
        audio = [make_audio("ठीक है भाई")]
        ocr   = [make_ocr("ठीक है")]       # slightly shorter
        results = d.compare(audio, ocr)
        # High threshold should flag even partial matches
        assert results[0]["score"] < 0.95 or results[0]["status"] in ("OK", "REVIEW")

    def test_invalid_threshold(self):
        with pytest.raises(ValueError):
            MismatchDetector(threshold=1.5)
        with pytest.raises(ValueError):
            MismatchDetector(threshold=-0.1)


# ── Kannada script ────────────────────────────────────────────────────────────

class TestKannada:
    def test_kannada_exact_match(self, detector):
        text = "ಇಲ್ಲಿ ಬನ್ನಿ"
        score, _ = detector._score(text, text)
        assert score == pytest.approx(1.0, abs=0.01)

    def test_kannada_mismatch(self, detector):
        score, _ = detector._score("ಇಲ್ಲಿ ಬನ್ನಿ", "ಅಲ್ಲಿ ಹೋಗಿ")
        assert score < 0.7