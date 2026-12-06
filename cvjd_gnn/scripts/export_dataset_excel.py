"""Export the existing team dataset to Excel without inventing samples or labels.

Optional export dependencies live in .cache/excel-export (XlsxWriter/openpyxl).
All cells containing source text are written as strings, never as formulas.
Long fields are split into consecutive columns and verified after reconstruction.
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".cache/excel-export"))
sys.path.insert(0, str(ROOT / "src"))

import openpyxl
import xlsxwriter

from cvjd_gnn.data import normalize_skills

SOURCE = Path(r"C:\Users\cptca\OneDrive\Desktop\Dataset_CV_JD_GNN_dedup.csv")
TEAM = ROOT / "data/processed/team_weak_v1"
REFERENCE = ROOT / "data/reference/vietjobs_it"
OUTPUT = ROOT / "data/exports/Dataset_CV_JD_GNN_3674CV_11022Cap.xlsx"


def read_csv(path):
    csv.field_size_limit(50_000_000)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        return reader.fieldnames, list(reader)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def chunks(text):
    # At most 30,000 UTF-16 code units per cell, below Excel's 32,767 limit.
    parts, current, units = [], [], 0
    for char in str(text):
        width = 2 if ord(char) > 0xFFFF else 1
        if units + width > 30000:
            parts.append("".join(current))
            current, units = [], 0
        current.append(char)
        units += width
    return parts + ["".join(current)]


def pack(headers, records):
    widths = {name: max((len(chunks(r.get(name, ""))) for r in records), default=1) for name in headers}
    columns = [name if widths[name] == 1 else f"{name}_part_{i+1}"
               for name in headers for i in range(widths[name])]
    packed = []
    for r in records:
        row = []
        for name in headers:
            value = r.get(name, "")
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                row.append(value)
            else:
                pieces = chunks("" if value is None else value)
                row.extend(pieces + [""] * (widths[name] - len(pieces)))
        packed.append(row)
    return columns, packed, widths


def main():
    original_headers, original = read_csv(SOURCE)
    cv_headers, cvs = read_csv(TEAM / "cvs.csv")
    jd_headers, jobs = read_csv(TEAM / "jobs.csv")
    pair_headers, pairs = read_csv(TEAM / "pairs.csv")
    ref_headers, reference = read_csv(REFERENCE / "jobs.csv")
    cv_by_id = {r["cv_id"]: r for r in cvs}
    jd_by_id = {r["jd_id"]: r for r in jobs}
    if len(cv_by_id) != len(cvs) or len(jd_by_id) != len(jobs):
        raise ValueError("Duplicate entity IDs")
    if len(original) != len(pairs):
        raise ValueError("Original and processed pair counts differ")
    original_lookup = {(r["cv_id"], r["jd_id"]): r for r in original}
    if len(original_lookup) != len(original):
        raise ValueError("Duplicate original pair")
    splits = {}
    label_map = {"Thấp": "low", "Trung bình": "medium", "Cao": "high"}
    for pair in pairs:
        cv_id, jd_id = pair["cv_id"], pair["jd_id"]
        raw = original_lookup[(cv_id, jd_id)]
        if cv_by_id[cv_id]["cv_text"] != raw["cv_text"] or jd_by_id[jd_id]["jd_text"] != raw["jd_description"]:
            raise ValueError("Original and normalized text differ")
        if pair["label"] != label_map.get(raw["heuristic_label"]) or pair["label_source"] != "heuristic":
            raise ValueError("Unexpected label transformation")
        if pair["split"] != raw["data_split"]:
            raise ValueError("Split changed")
        if cv_id in splits and splits[cv_id] != pair["split"]:
            raise ValueError("CV crosses splits")
        splits[cv_id] = pair["split"]
    for cv in cvs:
        cv["split"] = splits[cv["cv_id"]]
        cv["cv_text_sha256"] = hashlib.sha256(cv["cv_text"].encode("utf-8")).hexdigest()
    cv_headers += ["split", "cv_text_sha256"]

    cv_skills = {r["cv_id"]: normalize_skills(r["cv_skills"]) for r in cvs}
    jd_skills = {r["jd_id"]: normalize_skills(r["jd_skills"]) for r in jobs}
    names = sorted(set(s for values in [*cv_skills.values(), *jd_skills.values()] for s in values))
    skill_ids = {name: f"skill_{i:04d}" for i, name in enumerate(names, 1)}
    train_vocab = {s for cv_id, values in cv_skills.items() if splits[cv_id] == "train" for s in values}
    train_vocab.update(s for values in jd_skills.values() for s in values)
    skill_rows = [{"skill_id": skill_ids[name], "skill_name": name,
                   "in_training_context": "yes" if name in train_vocab else "no"} for name in names]
    cv_edges = [{"cv_id": cv_id, "skill_id": skill_ids[s], "relation": "has_skill", "split": splits[cv_id]}
                for cv_id, values in cv_skills.items() for s in values]
    jd_edges = [{"jd_id": jd_id, "skill_id": skill_ids[s], "relation": "requires_skill"}
                for jd_id, values in jd_skills.items() for s in values]
    provenance = json.loads((REFERENCE / "manifest.json").read_text(encoding="utf-8"))
    now = datetime.now(timezone(timedelta(hours=7))).isoformat(timespec="seconds")
    summary = [
        ("Tên bộ dữ liệu", "CV–JD GNN: bản xuất Excel từ dữ liệu nhóm hiện có"),
        ("Thời điểm xuất", now),
        ("Số CV duy nhất", len(cvs)),
        ("Số JD trong bộ cặp có nhãn", len(jobs)),
        ("Số cặp CV–JD", len(pairs)),
        ("JD Việt Nam tham khảo riêng", len(reference)),
        ("CV train / validation / test", json.dumps(dict(Counter(splits.values())), ensure_ascii=False)),
        ("Phân bố nhãn", json.dumps(dict(Counter(r['label'] for r in pairs)), ensure_ascii=False)),
        ("Nhãn do người đánh giá", sum(bool(r.get('human_label', '').strip()) for r in original)),
        ("Mức độ sẵn sàng", "Dùng thử pipeline GNN với nhãn yếu; chưa phải dataset đã được chuyên gia kiểm chứng."),
        ("Nguồn CV", "File do thành viên nhóm tổng hợp. Nguồn CV gốc, danh tính thật và quyền sử dụng chưa được xác minh; giữ nguyên thông tin nguồn khai báo."),
        ("Ý nghĩa nhãn", "low / medium / high là mức phù hợp từ quy tắc kỹ năng, không phải quyết định tuyển dụng hoặc xác suất trúng tuyển."),
        ("Huấn luyện GNN", "Dùng các sheet CVs, JDs, Pairs, Skills, CV_Skill, JD_Skill. Cạnh là quan hệ kỹ năng; nhãn CV–JD là mục tiêu dự đoán, không phải cạnh đầu vào."),
        ("Chống rò rỉ khi đánh giá", "Giữ split theo CV. Chỉ CV train gửi thông tin vào đồ thị huấn luyện; CV validation/test nhận thông tin một chiều. Skill ngoài training_context không dùng để fit mô hình."),
        ("JD_VN_ThamKhao", "JD lịch sử thuộc CNTT từ VietJobs; không có CV ghép cặp hoặc nhãn phù hợp. Không phải các vị trí đã xác minh còn tuyển theo thời gian thực."),
        ("Văn bản CV dài", "Excel giới hạn 32.767 ký tự/ô. Các cột *_part_1, *_part_2... chứa các đoạn liên tiếp; ghép trực tiếp theo thứ tự, không chèn ký tự, để khôi phục nội dung."),
        ("Du_lieu_goc", "Giữ đủ hàng và cột của CSV nhóm, chỉ tách trường dài để vừa Excel; không tạo thêm CV, JD hoặc nhãn."),
        ("Nạp vào code hiện tại", "Pipeline hiện đọc CSV trong data/processed/team_weak_v1. Excel này để xem, chia sẻ nội bộ và rà nhãn; chưa phải đầu vào Excel trực tiếp của CLI."),
        ("Lưu ý khi chia sẻ", "File chứa nguyên văn CV; chưa thực hiện ẩn danh dữ liệu cá nhân. Không xem đây là bộ CV công khai đã được cấp phép."),
    ]
    guide_rows = [{"Muc": k, "Noi_dung": v} for k, v in summary]
    sources = []
    for path, purpose in [(SOURCE, "CSV nhóm nguyên gốc"), (TEAM / "cvs.csv", "CV chuẩn hóa cho pipeline"),
                          (TEAM / "jobs.csv", "Danh mục JD trong bộ cặp"), (TEAM / "pairs.csv", "Cặp có nhãn heuristic"),
                          (REFERENCE / "jobs.csv", "JD Việt Nam tham khảo, không có nhãn CV–JD")]:
        sources.append({"file": str(path), "sha256": sha(path), "purpose": purpose,
                        "source_url": provenance["source"] if path.parent == REFERENCE else "",
                        "verification": "Nguồn được ghi nhận, không chứng minh quyền dùng CV hay chất lượng nhãn."})
    sources.append({"file": "VietJobs", "sha256": provenance["sha256"], "purpose": provenance["purpose"],
                    "source_url": provenance["homepage"], "verification": provenance["license_note"] + " Authors: " + provenance["authors"]})
    tables = [
        ("Huong_dan", ["Muc", "Noi_dung"], guide_rows),
        ("CVs", cv_headers, cvs),
        ("JDs", jd_headers, jobs),
        ("Pairs", pair_headers, pairs),
        ("Skills", ["skill_id", "skill_name", "in_training_context"], skill_rows),
        ("CV_Skill", ["cv_id", "skill_id", "relation", "split"], cv_edges),
        ("JD_Skill", ["jd_id", "skill_id", "relation"], jd_edges),
        ("JD_VN_ThamKhao", ref_headers, reference),
        ("Du_lieu_goc", original_headers, original),
        ("Nguon", ["file", "sha256", "purpose", "source_url", "verification"], sources),
    ]
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite: {OUTPUT}")
    workbook = xlsxwriter.Workbook(str(OUTPUT), {"constant_memory": True, "strings_to_formulas": False, "strings_to_urls": False})
    workbook.set_properties({"title": "CV–JD GNN — 3674 CV / 11022 pairs", "comments": "Export of existing data; heuristic labels, not human verified."})
    header_style = workbook.add_format({"bold": True, "font_color": "white", "bg_color": "#203864", "text_wrap": True})
    body_style = workbook.add_format({"valign": "top"})
    long_style = workbook.add_format({"valign": "top", "text_wrap": True})
    expected = {}
    for name, columns, records in tables:
        headers, packed, widths = pack(columns, records)
        expected[name] = (headers, packed, widths)
        sheet = workbook.add_worksheet(name)
        sheet.freeze_panes(1, 1)
        sheet.set_default_row(32)
        sheet.set_row(0, 32)
        for col, title in enumerate(headers):
            sheet.write_string(0, col, title, header_style)
            long = any(term in title for term in ["text", "description", "source", "Noi_dung", "purpose", "verification", "note"])
            sheet.set_column(col, col, 75 if long else 24, long_style if long else body_style)
        for i, row in enumerate(packed, 1):
            for j, value in enumerate(row):
                result = sheet.write_number(i, j, value) if isinstance(value, (int, float)) else sheet.write_string(i, j, value)
                if result != 0:
                    raise ValueError(f"Excel write failed at {name}:{i+1},{j+1}: {result}")
        sheet.autofilter(0, 0, len(packed), len(headers) - 1)
        print(f"Written {name}: {len(packed)} rows", flush=True)
    workbook.close()

    # Read every output cell with an independent library; no silent truncation,
    # formulas, row loss or source-text alteration is allowed.
    check = openpyxl.load_workbook(OUTPUT, read_only=True, data_only=False)
    try:
        for name, (headers, packed, _) in expected.items():
            stream = check[name].iter_rows()
            got_header = next(stream)
            if [c.value for c in got_header] != headers:
                raise ValueError(f"Headers changed: {name}")
            seen = 0
            for source_row, cells in zip(packed, stream, strict=True):
                got = ["" if c.value is None else c.value for c in cells]
                if got != source_row or any(c.data_type == "f" for c in cells):
                    raise ValueError(f"Round-trip mismatch: {name}, row {seen+2}")
                seen += 1
            if seen != len(packed):
                raise ValueError(f"Missing rows: {name}")
            print(f"Verified {name}: {seen} rows", flush=True)
    finally:
        check.close()
    report = {"output": str(OUTPUT), "bytes": OUTPUT.stat().st_size, "sha256": sha(OUTPUT),
              "exported_at": now, "source_sha256": sha(SOURCE),
              "sheets": {name: len(records) for name, _, records in tables},
              "split_columns": {name: {k: v for k, v in spec[2].items() if v > 1} for name, spec in expected.items()},
              "verification": "All cells read back unchanged; no formula cells; foreign keys and CV-disjoint splits verified.",
              "label_source": "heuristic", "human_verified": False}
    OUTPUT.with_suffix(".validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
