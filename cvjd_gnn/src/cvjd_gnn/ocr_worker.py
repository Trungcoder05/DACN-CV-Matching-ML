"""One image per process, read/write binary pipes; originals never touch disk."""
import io
import json
import sys
import unicodedata
import warnings


def recognize(raw, model_dir):
    from PIL import Image, ImageOps
    import tesserocr

    if not raw or len(raw) > 8 * 1024 * 1024:
        raise ValueError("Ảnh cần có nội dung và không vượt quá 8 MB.")
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(io.BytesIO(raw)) as original:
            if original.format not in {"PNG", "JPEG"}:
                raise ValueError("OCR chỉ nhận ảnh PNG/JPG.")
            width, height = original.size
            if width * height > 16_000_000 or max(width, height) > 8192:
                raise ValueError("Ảnh quá lớn: tối đa 16 triệu điểm ảnh và 8.192 px mỗi chiều.")
            picture = ImageOps.exif_transpose(original).convert("RGBA")
            background = Image.new("RGBA", picture.size, "white")
            picture = Image.alpha_composite(background, picture).convert("RGB")
    with tesserocr.PyTessBaseAPI(path=model_dir, lang="vie+eng", oem=tesserocr.OEM.LSTM_ONLY,
                               psm=tesserocr.PSM.AUTO) as api:
        api.SetImage(picture)
        text = unicodedata.normalize("NFC", api.GetUTF8Text())
        scores = api.AllWordConfidences()
        return {"text": text, "languages": ["vie", "eng"], "mean_confidence": api.MeanTextConf(),
                "low_confidence_words": sum(score < 65 for score in scores), "word_count": len(scores)}


def main():
    try:
        result = recognize(sys.stdin.buffer.read(8 * 1024 * 1024 + 1), sys.argv[1])
        code = 0
    except ValueError as exc:
        result, code = {"error": str(exc)}, 1
    except Exception:
        result, code = {"error": "OCR chưa đọc được ảnh. Kiểm tra ảnh và mô hình tiếng Việt/Anh đã cài."}, 1
    sys.stdout.buffer.write(json.dumps(result, ensure_ascii=False).encode("utf-8"))
    return code


if __name__ == "__main__":
    sys.exit(main())
