"""Evaluate fixed, non-personal phrases against the supplied CV image.

These references are only evaluation examples, never OCR correction rules.
The output deliberately excludes the CV text, contacts and credentials.
"""
import argparse
import base64
import json
import re
import time
import unicodedata
from pathlib import Path

from cvjd_gnn.ingestion import extract_document
from cvjd_gnn.profile import analyze_profile

REFERENCES = ["ỨNG TUYỂN THỰC TẬP SINH IT DEVELOPER", "KỸ NĂNG KỸ THUẬT",
              "Ngôn ngữ và framework", "Phát triển web", "API và kiến trúc",
              "Dữ liệu và tác vụ nền", "Kiểm thử và triển khai", "Quy trình GitHub",
              "HỌC VẤN", "KINH NGHIỆM DỰ ÁN", "Ngành Kỹ thuật phần mềm",
              "Thiết kế API, mô hình dữ liệu", "Hệ thống ERP theo mô-đun",
              "Nhân sự đa công ty", "HRM và dịch vụ thông báo", "OpenAPI", "Socket.IO", "JWT"]


def normalized(text):
    text = unicodedata.normalize("NFC", text).casefold()
    return " ".join(re.sub(r"[^\w\s]", " ", text).split())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("image", type=Path)
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    previous = normalized(args.before.read_text(encoding="utf-8-sig"))
    start = time.monotonic()
    result = extract_document(args.image.name, base64.b64encode(args.image.read_bytes()).decode("ascii"))
    current = normalized(result["cv_text"])
    rows = [{"reference": phrase, "before": normalized(phrase) in previous,
             "after": normalized(phrase) in current} for phrase in REFERENCES]
    profile = analyze_profile(result["cv_text"])
    report = {"method": result["method"], "seconds": round(time.monotonic() - start, 2),
              "ocr": result["ocr"], "phrases": rows, "reference_count": len(rows),
              "before_matched": sum(row["before"] for row in rows),
              "after_matched": sum(row["after"] for row in rows),
              "recognized_skills": profile["skills"],
              "note": "One supplied image, selected professional phrases; not full-CV accuracy or a held-out OCR benchmark.",
              "raw_cv_saved": False, "trained_on_this_cv": False}
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
