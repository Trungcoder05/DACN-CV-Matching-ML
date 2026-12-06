"""Download a pinned, public Vietnamese JD corpus; never invent CV-match labels."""
import csv
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

from cvjd_gnn.data import write_csv
from cvjd_gnn.profile import skills_in

ROOT = Path(__file__).resolve().parents[1]
REVISION = "ea140511b77935704e93d21c2973b72f46d48902"
URL = f"https://huggingface.co/datasets/dinhieufam/VietJobs/resolve/{REVISION}/VietJobs.csv"


def main():
    folder = ROOT / "data" / "raw" / "vietjobs"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / "VietJobs.csv"
    if not target.exists():
        part = folder / "VietJobs.csv.part"
        with urlopen(Request(URL, headers={"User-Agent": "CVMatch-StudentProject/0.2"}), timeout=60) as response, part.open("wb") as out:
            size = 0
            while chunk := response.read(1024 * 1024):
                size += len(chunk)
                if size > 300 * 1024 * 1024:
                    raise ValueError("Unexpected download size")
                out.write(chunk)
        part.replace(target)
    csv.field_size_limit(10_000_000)
    with target.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        columns = reader.fieldnames
        rows = list(reader)
    # Preserve source columns. An adapter is explicit after inspection of schema.
    report = {"source": URL, "homepage": "https://github.com/VinNLP/VietJobs", "revision": REVISION,
              "rows": len(rows), "columns": columns, "bytes": target.stat().st_size,
              "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
              "purpose": "Historical Vietnamese JD corpus; no CVs and no CV-JD suitability labels; not a live vacancies feed.",
              "license_note": "Source repository declares MIT; preserve original source and attribution.",
              "authors": "Hieu Pham-Dinh, Hung Nguyen Huy, Mo El-Haj"}
    output = ROOT / "data" / "reference" / "vietjobs_it"
    selected, seen = [], set()
    category_count = 0
    for row in rows:
        if row["category"] != "công_nghệ_thông_tin_kỹ_thuật_số":
            continue
        category_count += 1
        text = row["description"] + "\n" + row["requirements_text"]
        key = hashlib.sha256(" ".join((row["job_title"] + text).casefold().split()).encode()).hexdigest()
        if key in seen or not text.strip():
            continue
        seen.add(key)
        selected.append({"jd_id": "vietjobs_" + key[:16], "jd_title": row["job_title"], "jd_text": text,
                         "jd_skills": "; ".join(skills_in(row["technical_skills"] + " " + row["requirements_text"])), "source": URL})
    write_csv(output / "jobs.csv", ["jd_id", "jd_title", "jd_text", "jd_skills", "source"], selected)
    report["it_category_rows"] = category_count
    report["it_unique_jobs"] = len(selected)
    report["not_trainable_alone"] = "Supply consented CVs and independently reviewed pairs.csv; do not infer human labels from keyword overlap."
    (output / "manifest.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (folder / "provenance.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=True, indent=2))
    print("Column sample lengths:", {k: len(str(v)) for k, v in rows[0].items()})


if __name__ == "__main__":
    main()
