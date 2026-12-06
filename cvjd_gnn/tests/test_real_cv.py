import base64
import io
import zipfile

import pytest

from cvjd_gnn.data import DataError
from cvjd_gnn.ingestion import extract_document
from cvjd_gnn.profile import analyze_profile, skills_in


def encoded(raw):
    return base64.b64encode(raw).decode()


def test_docx_tables_and_headers_without_saving_original(tmp_path):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:tbl><w:tr><w:tc><w:p><w:r><w:t>Học vấn: Đại học. Python SQL project.</w:t></w:r></w:p></w:tc></w:tr></w:tbl></w:body></w:document>')
        archive.writestr("word/header1.xml", '<w:hdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:p><w:r><w:t>Portfolio GitHub</w:t></w:r></w:p></w:hdr>')
    result = extract_document("cv.docx", encoded(stream.getvalue()))
    assert "Học vấn" in result["cv_text"] and "Portfolio" in result["cv_text"]
    assert not list(tmp_path.iterdir())


def test_pdf_text_and_scanned_pdf_error():
    from pypdf import PdfWriter
    from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
    writer = PdfWriter()
    page = writer.add_blank_page(width=600, height=800)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"), NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})})
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 40 700 Td (Python SQL student project and education) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(stream)
    output = io.BytesIO()
    writer.write(output)
    assert "Python SQL" in extract_document("cv.pdf", encoded(output.getvalue()))["cv_text"]
    blank = PdfWriter()
    blank.add_blank_page(width=600, height=800)
    output = io.BytesIO()
    blank.write(output)
    with pytest.raises(DataError, match="văn bản"):
        extract_document("scan.pdf", encoded(output.getvalue()))


@pytest.mark.parametrize("filename,raw", [("cv.pdf", b"not pdf"), ("cv.docx", b"not zip"), ("cv.exe", b"not allowed"), ("cv.png", b"not image"), ("cv.json", b'{"cv_text":123}')])
def test_invalid_documents(filename, raw):
    with pytest.raises(DataError):
        extract_document(filename, encoded(raw))


def test_vietnamese_profile_evidence_and_skill_boundaries():
    profile = analyze_profile("Học vấn: Đại học CNTT\nDự án: Python, học máy, JavaScript và C++\nGitHub.com/example")
    assert {"python", "machine learning", "javascript", "c++"} <= set(profile["skills"])
    assert "java" not in profile["skills"] and "c" not in profile["skills"]
    assert profile["sections"][0]["found"] and not profile["sections"][1]["found"]
    assert skills_in("Django ReactJS postgres") == ("django", "postgresql", "react")


def test_backend_cv_frameworks_tools_and_ocr_spacing():
    # Anonymous technology excerpt; no real CV/contact details are stored.
    text = ("PHP 8.3 / Laravel 13, Ruby / Rails 8.1, Next. js 15, Node . js, ReactJS, TypeScript.\n"
            "Alpine.js, TailwindCSS, Blade, ERB, EJS; REST API, OpenAPI, MVC, CQRS.\n"
            "MySQL, Redis, Docker, Nginx, GitHub\nActions, Google Cloud.\n"
            "PHPUnit, Minitest, Supertest, PHPStan, Sequelize, Zod, BullMQ, Socket.IO.")
    found = set(skills_in(text))
    assert {"php", "laravel", "ruby", "ruby on rails", "next.js", "node.js", "react", "typescript",
            "alpine.js", "tailwind css", "blade", "erb", "ejs", "rest api", "openapi", "mvc", "cqrs",
            "mysql", "redis", "docker", "nginx", "github actions", "gcp", "phpunit", "minitest",
            "supertest", "phpstan", "sequelize", "zod", "bullmq", "socket.io"} <= found
    assert not {"java", "c", "python"} & found


def test_profile_skill_aliases_are_consistent_for_manual_input():
    profile = analyze_profile("Backend developer with Rails, NextJS and Google Cloud.",
                              ["Ruby on Rails", "Next JS", "Google Cloud Platform"])
    assert set(profile["supplied_skills"]) == {"ruby on rails", "next.js", "gcp"}
    assert set(profile["skills"]) == {"ruby on rails", "next.js", "gcp"}
    assert skills_in("Next.js Node.js Express.js") == ("express", "next.js", "node.js")


def test_project_section_can_recover_from_damaged_ocr_heading():
    text = ("KINH NGHIEM mr AN\nExample ERP\nhttps://github.com/example/erp\n"
            "Pham vi Quan tri don hang\nVai tro Backend developer\nCong nghe PHP Laravel MySQL\n"
            "Ket qua Co demo va kiem thu")
    section = next(s for s in analyze_profile(text)["sections"] if s["name"] == "Dự án")
    assert section["found"] and section["evidence_type"] == "project_context"
    assert "github.com/example/erp" in section["evidence"]


@pytest.mark.parametrize("text", [
    "Profile: github.com/example. PHP Laravel developer.",
    "Work experience: followed tutorial https://github.com/example/tutorial",
    "Vai tro backend developer. Cong nghe PHP. github.com/example",
    "Projection and projectors are office equipment.",
])
def test_project_detection_does_not_invent_projects_from_profile_links(text):
    assert not next(s for s in analyze_profile(text)["sections"] if s["name"] == "Dự án")["found"]


def test_section_punctuation_and_unaccented_vietnamese():
    profile = analyze_profile("HỌC   VẤN: Đại học\nDỰ–ÁN: web\nKinh nghiệm: developer\nhoc may")
    assert all(s["found"] for s in profile["sections"][:3])
    assert "machine learning" in profile["skills"]


def test_ambiguous_product_names_require_nearby_technical_context():
    assert not {"passport", "blade", "reverb", "horizon"} & set(skills_in(
        "Passport photo attached. Travel towards the horizon. Guitar reverb. Blade design."))
    assert {"passport", "blade", "reverb", "horizon"} <= set(skills_in(
        "Laravel PHP: Redis, Horizon, Reverb, Passport, Blade, Docker."))
