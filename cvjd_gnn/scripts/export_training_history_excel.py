"""Export exactly the input datasets recorded in the existing training runs."""
import json
from collections import Counter
from pathlib import Path

from export_dataset_excel import ROOT, openpyxl, pack, read_csv, sha, xlsxwriter

OUTPUT = ROOT / "data/exports/TOAN_BO_DATASET_DA_DUNG_TRAIN_GNN.xlsx"
DATASETS = {"Team": ROOT / "data/processed/team_weak_v1", "Demo": ROOT / "data/demo"}


def main():
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite {OUTPUT}")
    tables, run_rows, sources, summaries = [], [], [], []
    runs = sorted((ROOT / "runs").glob("*/run.json"))
    if not runs:
        raise ValueError("No recorded training runs")
    matched = set()
    for run_path in runs:
        run = json.loads(run_path.read_text(encoding="utf-8-sig"))
        for prefix, folder in DATASETS.items():
            if all((folder / name).is_file() and sha(folder / name) == expected
                   for name, expected in run["data_sha256"].items()):
                matched.add(prefix)
                run_rows.append({"run": run_path.parent.name, "dataset_sheets": prefix,
                                 "dataset_kind": run["dataset"]["dataset_kind"],
                                 "created_at_utc": run["created_at_utc"], "cv_count": run["dataset"]["cvs"],
                                 "jd_count": run["dataset"]["jobs"], "pair_count": run["dataset"]["pairs"],
                                 "hash_check": "ALL_MATCH", "config": json.dumps(run["config"], ensure_ascii=False),
                                 "protocol": run["protocol"], "run_file": str(run_path)})
                break
        else:
            raise ValueError(f"Cannot locate unchanged dataset for {run_path}")
    for prefix, folder in DATASETS.items():
        if prefix not in matched:
            continue
        cv_headers, cvs = read_csv(folder / "cvs.csv")
        jd_headers, jobs = read_csv(folder / "jobs.csv")
        pair_headers, pairs = read_csv(folder / "pairs.csv")
        cv_ids, jd_ids = {r["cv_id"] for r in cvs}, {r["jd_id"] for r in jobs}
        if len(cv_ids) != len(cvs) or len(jd_ids) != len(jobs):
            raise ValueError("Duplicate entity IDs")
        cv_split = {}
        for pair in pairs:
            if pair['cv_id'] not in cv_ids or pair['jd_id'] not in jd_ids:
                raise ValueError("Broken foreign key")
            if pair['cv_id'] in cv_split and cv_split[pair['cv_id']] != pair['split']:
                raise ValueError("CV belongs to multiple splits")
            cv_split[pair['cv_id']] = pair['split']
        tables.extend([(prefix + "_CVs", cv_headers, cvs), (prefix + "_JDs", jd_headers, jobs)])
        for split, suffix in [("train", "Train"), ("validation", "Validation"), ("test", "Test")]:
            subset = [row for row in pairs if row["split"] == split]
            tables.append((prefix + "_" + suffix, pair_headers, subset))
            summaries.append({"dataset": prefix, "split": split,
                              "CVs": len({r['cv_id'] for r in subset}), "pairs": len(subset),
                              "label_sources": json.dumps(dict(Counter(r['label_source'] for r in subset))),
                              "purpose": {"train": "Cập nhật trọng số mô hình", "validation": "Chọn checkpoint, dừng sớm",
                                          "test": "Đánh giá sau huấn luyện"}[split]})
        for filename in ["cvs.csv", "jobs.csv", "pairs.csv", "manifest.json"]:
            path = folder / filename
            sources.append({"dataset": prefix, "file": str(path), "sha256": sha(path),
                            "manifest": path.read_text(encoding="utf-8-sig") if filename == "manifest.json" else ""})
    notes = [
        ("Phạm vi", "Toàn bộ bộ dữ liệu đầu vào của các lần chạy có run.json trong runs/ tại thời điểm xuất; hash từng CSV/manifest đã khớp với hồ sơ huấn luyện."),
        ("Bộ chính Team", "3.674 CV, 21 JD, 11.022 cặp CV–JD; dùng cho team_weak_v1. Nhãn heuristic, nguồn CV gốc chưa xác minh."),
        ("Bộ Demo", "60 CV, 3 JD, 180 cặp GIẢ LẬP; dùng chung cho demo và demo_try_01. Xuất một lần, không nhân đôi số mẫu vì train hai lần."),
        ("Train chính", "2.589 CV / 7.767 cặp trực tiếp cập nhật trọng số; không gọi toàn bộ 3.674 CV là số CV dùng để cập nhật trọng số."),
        ("Validation / Test", "Giữ riêng để chọn và đánh giá mô hình; không gộp vào Train."),
        ("Cách xem đầy đủ một cặp", "Mở Team_Train/Validation/Test: cv_id nối đến Team_CVs, jd_id nối đến Team_JDs. Tương tự với các sheet Demo. Các sheet CVs/JDs chứa toàn văn và kỹ năng."),
        ("CV dài", "Các cột cv_text_part_1, cv_text_part_2... là phần liên tiếp của cv_text. Ghép trực tiếp theo thứ tự, không thêm dấu cách/xuống dòng, để khôi phục văn bản đầy đủ."),
        ("Dựng GNN", "Dùng kỹ năng trong CVs/JDs để dựng quan hệ CV–Skill–JD theo code dự án. Nhãn cặp là mục tiêu học, không thêm nhãn vào đồ thị đầu vào."),
        ("VietJobs không nằm trong file này", "48.092 JD gốc và 1.857 JD CNTT tham khảo đã được lưu trong dự án, nhưng không có trong dữ liệu train của các run trên."),
        ("CV người dùng tải lên web", "Không tự đưa vào huấn luyện. File này không bao gồm CV tải lên để phân tích trên web."),
        ("Chất lượng nhãn", "Nhãn Team do quy tắc tạo, không phải nhãn chuyên gia. Nhãn Demo là giả lập để kiểm thử, không dùng làm kết quả nghiên cứu thực tế."),
        ("Bảo toàn dữ liệu", "Giữ nguyên nội dung CSV đầu vào; chỉ chia cột văn bản quá dài để phù hợp Excel. Các file CSV và checkpoint gốc không bị sửa."),
    ]
    guide = [{"Muc": k, "Noi_dung": v} for k, v in notes]
    tables = [("Huong_dan", ["Muc", "Noi_dung"], guide),
              ("Thong_ke", list(summaries[0]), summaries),
              ("Lich_su_train", list(run_rows[0]), run_rows), *tables,
              ("Nguon_va_hash", list(sources[0]), sources)]
    workbook = xlsxwriter.Workbook(str(OUTPUT), {"constant_memory": True, "strings_to_formulas": False,
                                               "strings_to_urls": False})
    header = workbook.add_format({"bold": True, "font_color": "white", "bg_color": "#203864", "text_wrap": True})
    normal = workbook.add_format({"valign": "top"})
    text_format = workbook.add_format({"valign": "top", "text_wrap": True})
    expected = {}
    for name, columns, records in tables:
        headers, values, widths = pack(columns, records)
        expected[name] = (headers, values, widths)
        sheet = workbook.add_worksheet(name)
        sheet.freeze_panes(1, 1)
        sheet.set_default_row(32)
        for col, title in enumerate(headers):
            sheet.write_string(0, col, title, header)
            long = any(t in title for t in ["text", "source", "Noi_dung", "manifest", "config", "purpose", "file"])
            sheet.set_column(col, col, 75 if long else 24, text_format if long else normal)
        for i, row in enumerate(values, 1):
            for j, value in enumerate(row):
                result = sheet.write_number(i, j, value) if isinstance(value, (int, float)) else sheet.write_string(i, j, value)
                if result != 0:
                    raise ValueError(f"Excel write failed: {name}:{i+1},{j+1}")
        sheet.autofilter(0, 0, len(values), len(headers) - 1)
        print(f"Written {name}: {len(values)} rows", flush=True)
    workbook.close()
    check = openpyxl.load_workbook(OUTPUT, read_only=True, data_only=False)
    try:
        for name, (headers, values, _) in expected.items():
            stream = check[name].iter_rows()
            if [c.value for c in next(stream)] != headers:
                raise ValueError(f"Changed headers: {name}")
            for expected_row, cells in zip(values, stream, strict=True):
                if ["" if c.value is None else c.value for c in cells] != expected_row or any(c.data_type == 'f' for c in cells):
                    raise ValueError(f"Changed data/formula: {name}")
            print(f"Verified {name}", flush=True)
    finally:
        check.close()
    report = {"output": str(OUTPUT), "bytes": OUTPUT.stat().st_size, "sha256": sha(OUTPUT),
              "runs": [r["run"] for r in run_rows], "unique_datasets": sorted(matched),
              "sheets": {name: len(records) for name, _, records in tables}, "splits": summaries,
              "verification": "All input hashes match training records; all exported cells read back unchanged; CV-disjoint splits and foreign keys checked."}
    OUTPUT.with_suffix(".validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
