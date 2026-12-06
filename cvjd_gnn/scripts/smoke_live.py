"""Read public sources; exercise inference with a fictitious CV, no personal data."""
import json
from pathlib import Path
from cvjd_gnn.web import InferenceService

service = InferenceService(Path("runs"))
report = {}
for market in ("vn", "international"):
    result = service.opportunities({"cv_text": "TEST CV - NOT A REAL PERSON. Education: Computer Science. Projects: Python Django REST API SQL Git Docker Linux. Skills: C++ and English.", "market": market, "run_id": "team_weak_v1", "entry_only": False, "top_k": 3})
    report[market] = {"feed": result["feed"], "total_candidates": result["total_candidates"],
                      "results": [{k: j[k] for k in ("jd_title", "company", "location", "apply_url", "skill_coverage", "gnn_score")} for j in result["ranked_jobs"]], "warnings": result["warnings"]}
Path("reports/live_smoke.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(report, ensure_ascii=True, indent=2))
if any(r["feed"]["stale"] for r in report.values()):
    raise SystemExit(1)
