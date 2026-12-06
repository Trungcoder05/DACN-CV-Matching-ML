"""Local OCR dispatch; bounded worker lifetime and no temporary CV files."""
import base64
import importlib.util
import json
import os
import subprocess
import sys
import threading
from pathlib import Path

from .data import DataError

ROOT = Path(__file__).resolve().parents[2]
WINDOWS_SCRIPT = Path(__file__).with_name("windows_ocr.ps1")
SLOTS = threading.BoundedSemaphore(2)


def model_directory():
    return Path(os.environ.get("CVJD_OCR_DATA", ROOT / "models/ocr/tessdata"))


def bilingual_available():
    return (all((model_directory() / (lang + ".traineddata")).is_file() for lang in ("vie", "eng"))
            and importlib.util.find_spec("tesserocr") is not None
            and importlib.util.find_spec("PIL") is not None)


def read_image(raw):
    if not SLOTS.acquire(timeout=5):
        raise DataError("OCR đang xử lý ảnh khác. Vui lòng thử lại sau ít giây.")
    try:
        if bilingual_available():
            result = subprocess.run(
                [sys.executable, "-X", "utf8", "-m", "cvjd_gnn.ocr_worker", str(model_directory())],
                input=raw, capture_output=True, timeout=60,
                env={**os.environ, "OMP_THREAD_LIMIT": "2"},
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            output = json.loads(result.stdout.decode("utf-8"))
            if result.returncode:
                raise DataError(output.get("error", "OCR Việt–Anh chưa đọc được ảnh này."))
            warnings = ["OCR Việt–Anh có thể còn sai tên riêng, số hoặc tên công nghệ; hãy kiểm tra trước khi phân tích."]
            if output["low_confidence_words"]:
                warnings.append(f"Có {output['low_confidence_words']} từ OCR chưa chắc chắn; độ tin cậy này không phải độ chính xác đã kiểm chứng.")
            return {"text": output["text"], "method": "Tesseract LSTM · tiếng Việt + English",
                    "warnings": warnings,
                    "ocr": {k: output[k] for k in ("languages", "mean_confidence", "low_confidence_words", "word_count")}}
        if os.name != "nt":
            raise DataError("Chưa cài OCR Việt–Anh. Chạy scripts/setup_ocr.py và cài extra ocr; hoặc dùng PDF có văn bản/DOCX.")
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-File", str(WINDOWS_SCRIPT)],
            input=base64.b64encode(raw).decode("ascii"), text=True, capture_output=True,
            encoding="utf-8", timeout=35, creationflags=subprocess.CREATE_NO_WINDOW,
        )
        if result.returncode:
            raise DataError("Windows OCR chưa đọc được ảnh. Hãy dùng ảnh rõ nét hoặc PDF/DOCX.")
        output = json.loads(result.stdout.lstrip("\ufeff"))
        return {"text": output["text"], "method": "Windows OCR (" + output["language"] + ")",
                "warnings": ["Chưa cài OCR Việt–Anh; đang dùng OCR dự phòng " + output["language"]
                             + ". Chữ tiếng Việt có thể sai dấu. Hãy kiểm tra hoặc dùng PDF có văn bản."],
                "ocr": {"languages": [output["language"]], "fallback": True}}
    except DataError:
        raise
    except subprocess.TimeoutExpired as exc:
        raise DataError("OCR mất quá nhiều thời gian. Hãy dùng ảnh nhỏ hơn hoặc PDF có văn bản.") from exc
    except (OSError, ValueError, KeyError) as exc:
        raise DataError("Không khởi động được OCR. Kiểm tra cài đặt hoặc dùng PDF có văn bản/DOCX.") from exc
    finally:
        SLOTS.release()
