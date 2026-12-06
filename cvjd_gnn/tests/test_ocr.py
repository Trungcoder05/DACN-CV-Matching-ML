import base64
import io
import json
import subprocess
from difflib import SequenceMatcher
from pathlib import Path
from types import SimpleNamespace

import pytest

from cvjd_gnn.data import DataError
from cvjd_gnn.ingestion import extract_document
from cvjd_gnn import ocr


def test_bilingual_worker_preserves_utf8_and_never_writes_uploaded_file(monkeypatch, tmp_path):
    monkeypatch.setattr(ocr, "bilingual_available", lambda: True)
    expected = "KỸ NĂNG KỸ THUẬT\nKiểm thử và triển khai: PHP, Laravel, Ruby on Rails."
    def worker(args, **kwargs):
        assert kwargs["input"] == b"\x89PNG\r\n\x1a\nmock"
        assert kwargs["timeout"] == 60 and kwargs["env"]["OMP_THREAD_LIMIT"] == "2"
        assert "-m" in args and "cvjd_gnn.ocr_worker" in args
        return SimpleNamespace(returncode=0, stdout=json.dumps({"text": expected, "languages": ["vie", "eng"],
            "mean_confidence": 93, "low_confidence_words": 2, "word_count": 18}).encode("utf-8"))
    monkeypatch.setattr(ocr.subprocess, "run", worker)
    monkeypatch.chdir(tmp_path)
    result = extract_document("cv.png", base64.b64encode(b"\x89PNG\r\n\x1a\nmock").decode())
    assert result["cv_text"] == expected
    assert result["ocr"]["languages"] == ["vie", "eng"]
    assert result["warnings"] and list(tmp_path.iterdir()) == []


def test_worker_failure_is_visible_and_does_not_silently_use_english(monkeypatch):
    monkeypatch.setattr(ocr, "bilingual_available", lambda: True)
    monkeypatch.setattr(ocr.subprocess, "run", lambda *a, **k: SimpleNamespace(
        returncode=1, stdout=json.dumps({"error": "Ảnh quá lớn"}).encode("utf-8")))
    with pytest.raises(DataError, match="Ảnh quá lớn"):
        ocr.read_image(b"image")


def test_timeout_releases_slot_for_next_upload(monkeypatch):
    monkeypatch.setattr(ocr, "bilingual_available", lambda: True)
    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(args[0], 60)
    monkeypatch.setattr(ocr.subprocess, "run", timeout)
    for _ in range(3):
        with pytest.raises(DataError, match="quá nhiều thời gian"):
            ocr.read_image(b"image")


@pytest.mark.skipif(ocr.os.name != "nt", reason="Windows fallback")
def test_missing_models_discloses_english_fallback(monkeypatch):
    monkeypatch.setattr(ocr, "bilingual_available", lambda: False)
    monkeypatch.setattr(ocr.subprocess, "run", lambda *a, **k: SimpleNamespace(
        returncode=0, stdout=json.dumps({"text": "English fallback text", "language": "en-US"})))
    result = ocr.read_image(b"image")
    assert result["ocr"]["fallback"] is True
    assert "en-US" in result["warnings"][0] and "dự phòng" in result["warnings"][0]


@pytest.mark.skipif(not ocr.bilingual_available(), reason="Install OCR extra and weights")
def test_real_ocr_reads_vietnamese_accents_and_english_technologies():
    from PIL import Image, ImageDraw, ImageFont
    font_file = Path("C:/Windows/Fonts/arial.ttf")
    if not font_file.exists():
        pytest.skip("Vietnamese test font not available")
    font = ImageFont.truetype(str(font_file), 40)
    lines = ["KỸ NĂNG KỸ THUẬT", "Ngôn ngữ và framework", "PHP Laravel, Ruby on Rails, Next.js",
             "Kiểm thử và triển khai", "MySQL, Redis, Docker, GitHub Actions"]
    picture = Image.new("RGB", (1100, 400), "white")
    draw = ImageDraw.Draw(picture)
    for index, line in enumerate(lines):
        draw.text((45, 35 + index * 65), line, font=font, fill="black")
    payload = io.BytesIO()
    picture.save(payload, format="PNG")
    result = ocr.read_image(payload.getvalue())
    normalized = " ".join(result["text"].split())
    # OCR may miss an individual accent; catch broad Vietnamese/encoding
    # regressions while requiring the technical names to remain exact.
    assert SequenceMatcher(None, " ".join(lines), normalized).ratio() >= 0.985
    for phrase in ["KỸ NĂNG KỸ THUẬT", "Ngôn ngữ", "Kiểm thử", "triển khai",
                   "Ruby on Rails", "Next.js", "MySQL", "GitHub Actions"]:
        assert phrase in normalized


@pytest.mark.skipif(not ocr.bilingual_available(), reason="Install OCR extra and weights")
def test_image_pixel_limit_before_recognition():
    from PIL import Image
    from cvjd_gnn.ocr_worker import recognize
    payload = io.BytesIO()
    Image.new("L", (5000, 3500), "white").save(payload, format="PNG")
    with pytest.raises(ValueError, match="Ảnh quá lớn"):
        recognize(payload.getvalue(), str(ocr.model_directory()))
