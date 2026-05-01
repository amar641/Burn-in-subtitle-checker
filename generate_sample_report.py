"""
Script to generate a sample HTML report with realistic demo data.
Run: python generate_sample_report.py
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.report_generator import ReportGenerator
from src.mismatch_detector import MismatchDetector

# ── Realistic demo data (Hindi + Kannada mixed) ───────────────────────────────
demo_segments = [
    # timestamp, audio, ocr, score, status
    (10.2,  "वो कहाँ गई थी",              "वो कहाँ गया था",          0.61, "REVIEW"),
    (23.5,  "मुझे नहीं पता था",            "मुझे नहीं पता था",         0.98, "OK"),
    (38.1,  "आज बहुत गर्मी है",            "आज बहुत ठंड है",           0.45, "REVIEW"),
    (45.7,  "ठीक है भाई",                  "ठीक है भाई",               0.97, "OK"),
    (59.3,  "क्या तुमने खाना खाया",        "क्या तुमने खाना खाया",     0.99, "OK"),
    (67.8,  "वो लड़की बहुत चालाक है",      "वो लड़की बहुत चालाक है",    0.96, "OK"),
    (81.2,  "मैं कल वापस आऊँगा",           "मैं कल वापस आऊँगी",        0.72, "REVIEW"),
    (92.4,  "इसे यहाँ रख दो",              "इसे यहाँ रख दो",            1.00, "OK"),
    (105.0, "ಅವನು ಎಲ್ಲಿ ಹೋದ",             "ಅವನು ಎಲ್ಲಿ ಹೋದ",           0.98, "OK"),
    (118.3, "ಇಲ್ಲಿ ಬನ್ನಿ ಎಲ್ಲರೂ",         "ಇಲ್ಲಿ ಬರ್ರಿ ಎಲ್ಲರೂ",       0.68, "REVIEW"),
    (130.5, "ಇಂದು ಬಹಳ ಚಳಿ ಇದೆ",          "ಇಂದು ಬಹಳ ಚಳಿ ಇದೆ",         0.95, "OK"),
    (141.7, "ನಮ್ಮ ಊರಿಗೆ ಹೋಗೋಣ",          "ನಮ್ಮ ಊರಿಗೆ ಹೋಗಲಾಗದು",      0.38, "REVIEW"),
    (155.2, "वो अभी तक नहीं आया",          "",                          0.00, "REVIEW"),
    (163.8, "सब ठीक हो जाएगा",             "सब ठीक हो जाएगा",           0.99, "OK"),
    (178.1, "यह काम बहुत मुश्किल है",       "यह काम बहुत मुश्किल है",    0.97, "OK"),
    (189.6, "तुम मेरे दोस्त हो",            "तुम मेरे दुश्मन हो",        0.52, "REVIEW"),
    (202.3, "ಅವಳು ತುಂಬಾ ಒಳ್ಳೆಯವಳು",     "ಅವಳು ತುಂಬಾ ಒಳ್ಳೆಯವಳು",    0.99, "OK"),
    (215.0, "मुझे माफ कर दो",               "मुझे माफ कर दो",            1.00, "OK"),
    (228.4, "कल मिलते हैं",                 "कल मिलेंगे",               0.64, "REVIEW"),
    (240.0, "ಧನ್ಯವಾದಗಳು",                  "ಧನ್ಯವಾದಗಳು",               1.00, "OK"),
]

results = []
for ts, audio, ocr, score, status in demo_segments:
    breakdown = {
        "sequence_ratio":   round(score * 0.97 + 0.01, 3),
        "token_sort_ratio": round(score * 1.01, 3),
        "jaccard_overlap":  round(score * 0.96, 3),
    }
    results.append({
        "timestamp":  ts,
        "start":      round(ts - 2.5, 1),
        "end":        round(ts + 2.5, 1),
        "audio_text": audio,
        "ocr_text":   ocr,
        "score":      score,
        "status":     status,
        "breakdown":  breakdown,
    })

out = "sample_output/sample_report.html"
os.makedirs("sample_output", exist_ok=True)
gen = ReportGenerator()
gen.generate(results, out, "sample_hindi_kannada_video", threshold=0.70, language="hi")
print(f"  Sample report generated: {out}")
