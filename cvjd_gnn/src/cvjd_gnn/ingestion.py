"""Bounded, local CV extraction. Uploaded originals are never saved."""
import base64
import io
import json
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from .data import DataError

MAX_FILE = 8 * 1024 * 1024
MAX_TEXT = 100_000


def extract_document(filename, encoded):
    if not isinstance(filename, str) or not isinstance(encoded, str):
        raise DataError("Tên tệp và dữ liệu tệp không hợp lệ.")
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (ValueError, TypeError) as exc:
        raise DataError("Dữ liệu tệp bị hỏng.") from exc
    if not raw or len(raw) > MAX_FILE:
        raise DataError("Tệp phải có nội dung và không vượt quá 8 MB.")
    suffix = Path(filename).suffix.casefold()
    warnings, skills, ocr = [], None, None
    try:
        if suffix in {".txt", ".json"}:
            text = raw.decode("utf-8-sig")
            if suffix == ".json":
                record = json.loads(text)
                if not isinstance(record, dict) or not isinstance(record.get("cv_text"), str):
                    raise DataError("JSON cần trường cv_text dạng văn bản.")
                text, skills = record["cv_text"], record.get("cv_skills")
                if skills is not None and not (isinstance(skills, str) or
                        isinstance(skills, list) and all(isinstance(x, str) for x in skills)):
                    raise DataError("cv_skills phải là chuỗi hoặc danh sách chuỗi.")
            method = "Văn bản UTF-8"
        elif suffix == ".docx":
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                if sum(x.file_size for x in archive.infolist()) > 32 * 1024 * 1024:
                    raise DataError("DOCX có nội dung giải nén quá lớn.")
                names = [n for n in archive.namelist() if n == "word/document.xml" or
                         (n.startswith(("word/header", "word/footer")) and n.endswith(".xml"))]
                if "word/document.xml" not in names:
                    raise DataError("Không phải tệp DOCX hợp lệ.")
                paragraphs = []
                ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
                for name in names:
                    xml = archive.read(name)
                    if b"<!DOCTYPE" in xml or b"<!ENTITY" in xml:
                        raise DataError("DOCX chứa XML không được hỗ trợ.")
                    root = ElementTree.fromstring(xml)
                    for paragraph in root.iter(ns + "p"):
                        paragraphs.append("".join(node.text or "" for node in paragraph.iter(ns + "t")))
                text = "\n".join(paragraphs)
            method = "DOCX: văn bản, bảng, đầu/chân trang"
            warnings.append("Ảnh nhúng trong DOCX chưa được đọc; kiểm tra thứ tự nội dung nếu CV có nhiều cột.")
        elif suffix == ".pdf":
            if not raw.startswith(b"%PDF-"):
                raise DataError("Tệp không có định dạng PDF hợp lệ.")
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(raw))
            if reader.is_encrypted:
                raise DataError("PDF có mật khẩu. Hãy xuất bản PDF không khóa để đọc.")
            if len(reader.pages) > 15:
                raise DataError("Chỉ đọc CV tối đa 15 trang.")
            parts = []
            for page in reader.pages:
                content = page.get_contents()
                if content and len(content.get_data()) > 8 * 1024 * 1024:
                    raise DataError("Trang PDF có nội dung quá phức tạp.")
                parts.append(page.extract_text() or "")
            text = "\n".join(parts)
            if any(len(part.strip()) < 20 for part in parts):
                warnings.append("Có trang ít hoặc không có văn bản. PDF scan cần xuất trang thành PNG/JPG để đọc OCR.")
            method = "PDF có lớp văn bản"
        elif suffix in {".png", ".jpg", ".jpeg"}:
            if not (raw.startswith(b"\x89PNG\r\n\x1a\n") or raw.startswith(b"\xff\xd8\xff")):
                raise DataError("Tệp không phải ảnh PNG/JPG hợp lệ.")
            from .ocr import read_image
            output = read_image(raw)
            text, method, ocr = output["text"], output["method"], output["ocr"]
            warnings.extend(output["warnings"])
        else:
            raise DataError("Hỗ trợ PDF, DOCX, PNG, JPG, TXT, JSON. Với DOC cũ, hãy lưu thành DOCX.")
    except DataError:
        raise
    except Exception as exc:
        raise DataError("Không đọc được tệp này. Hãy xuất lại PDF/DOCX hoặc dán văn bản CV.") from exc
    text = text.replace("\x00", "").strip()
    if len(text) < 20:
        raise DataError("Không đọc đủ văn bản CV. Với PDF scan, hãy tải ảnh PNG/JPG hoặc dán nội dung.")
    if len(text) > MAX_TEXT:
        raise DataError("Văn bản CV vượt quá 100.000 ký tự.")
    return {"cv_text": text, "cv_skills": skills, "method": method, "warnings": warnings, "ocr": ocr}
