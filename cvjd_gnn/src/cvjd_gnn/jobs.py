"""Public vacancies fetched without transmitting CV content. Bounded TTL cache."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
import re
import threading
import time
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from .profile import fold, normalize_profile_skills, skills_in

TTL = 900
IT_TITLE = re.compile(r"\b(software|developer|devops|sre|it|ict|cloud|backend|frontend|full[\s-]?stack|cyber\w*|embedded|firmware|ai|machine learning|lap trinh|cong nghe thong tin|data\s+(?:scientist|science|analyst|analytics|engineer|architect|platform|warehouse)|database|ui\s*/\s*ux|(?:ui|ux)\s+designer)\b", re.I)
NON_IT_ROLE = re.compile(r"\b(business\s+develop(?:ment|er)|(?:hr|human resources|nhan su)\s+(?:intern\w*|specialist|officer|executive|manager|generalist)|learning\s*(?:&|and)\s*development|recruit(?:er|ment)|talent acquisition|sales\s+(?:intern\w*|representative|executive|specialist|manager|engineer|development))\b", re.I)
NON_IT_FIELD = re.compile(r"\b(mechanical|manufacturing|production|food|pharma\w*|accounting|marketing|sales|human resources|nhan su|co khi)\b", re.I)
AMBIGUOUS_IT_TITLE = re.compile(r"\b(qa|tester|testing|quality assurance|automation|(?:business|systems?) analyst)\b", re.I)
SOFTWARE_CONTEXT = re.compile(r"\b(software|web|mobile|api|sql|selenium|playwright|cypress|postman|pytest|junit|javascript|typescript|kiem thu phan mem)\b", re.I)
GENERAL_SKILLS = {"english", "agile", "scrum"}
ENTRY_TITLE = re.compile(r"\b(intern\w*|junior|fresher|entry|graduate|trainee|thuc tap)\b", re.I)


def is_it_job(title, text="", *, allow_ambiguous=False):
    """Classify the role, not the presence of generic 'development/testing'.

    Ambiguous QA/testing titles may be fetched for inspection, but must have
    software context before they enter the result set. This is a rule-based
    scope filter, not a trained occupation or applicant suitability classifier.
    """
    title = fold(title)
    if NON_IT_ROLE.search(title):
        return False
    if IT_TITLE.search(title):
        return True
    if NON_IT_FIELD.search(title):
        return False
    return bool(AMBIGUOUS_IT_TITLE.search(title) and
                (allow_ambiguous or SOFTWARE_CONTEXT.search(fold(text))))


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.skip += 1
        if tag in {"p", "li", "br", "div", "h2", "h3"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.skip = max(0, self.skip - 1)
        if tag in {"p", "li", "div"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def plain(html):
    parser = PlainText()
    parser.feed(html or "")
    return "\n".join(line.strip() for line in "".join(parser.parts).splitlines() if line.strip())[:30000]


def safe_url(value):
    try:
        parsed = urlsplit(value)
        return value if parsed.scheme == "https" and parsed.hostname and not parsed.username else ""
    except (TypeError, ValueError):
        return ""


def fetch_json(url):
    request = Request(url, headers={"User-Agent": "CVMatch-StudentProject/0.2", "Accept": "application/json"})
    with urlopen(request, timeout=12) as response:
        raw = response.read(8 * 1024 * 1024 + 1)
    if len(raw) > 8 * 1024 * 1024:
        raise ValueError("Provider response too large")
    return json.loads(raw)


def bosch_jobs():
    base = "https://api.smartrecruiters.com/v1/companies/BoschGroup/postings"
    listings = []
    for offset in (0, 100):
        data = fetch_json(f"{base}?limit=100&offset={offset}&country=vn")
        listings.extend(data["content"])
        if len(listings) >= data["totalFound"]:
            break
    candidates = [x for x in listings if is_it_job(x.get("name", ""), allow_ambiguous=True)][:40]

    def detail(row):
        if not str(row["id"]).isdigit():
            raise ValueError("Invalid posting id")
        job = fetch_json(base + "/" + row["id"])
        if job.get("visibility", "PUBLIC") != "PUBLIC":
            return None
        sections = job.get("jobAd", {}).get("sections", {})
        description = plain(sections.get("jobDescription", {}).get("text", ""))
        qualifications = plain(sections.get("qualifications", {}).get("text", ""))
        text = description + "\n" + qualifications
        title = job.get("name", row["name"])
        if not is_it_job(title, text):
            return None
        location = job.get("location", row.get("location", {}))
        level = job.get("experienceLevel", row.get("experienceLevel", {})).get("label", "")
        return {"jd_id": "bosch_" + row["id"], "jd_title": title,
                "company": job.get("company", row.get("company", {})).get("name", "Bosch Group"),
                "jd_text": text, "jd_skills": list(skills_in(title + "\n" + text)),
                "location": location.get("fullLocation") or ", ".join(filter(None, [location.get("city"), location.get("country")])),
                "country": location.get("country", ""), "remote": bool(location.get("remote")),
                "employment_level": level, "is_entry": bool(ENTRY_TITLE.search(fold(row["name"] + " " + level))),
                "apply_url": safe_url(job.get("applyUrl", "")), "posted_at": job.get("releasedDate", row.get("releasedDate", "")),
                "source": "SmartRecruiters / Bosch", "source_url": "https://careers.smartrecruiters.com/BoschGroup"}
    jobs, failed = [], 0
    with ThreadPoolExecutor(max_workers=4) as pool:
        for future in as_completed([pool.submit(detail, row) for row in candidates]):
            try:
                job = future.result()
                if job and job["apply_url"] and job["jd_text"].strip():
                    jobs.append(job)
            except Exception:
                failed += 1
    if candidates and failed == len(candidates):
        raise OSError("Could not retrieve vacancy descriptions")
    notes = ["Việt Nam: nguồn hiện tại là Bosch, tối đa 200 tin gần nhất và 40 tin CNTT; chưa bao phủ toàn thị trường."]
    if failed:
        notes.append(f"Không đọc được chi tiết {failed} tin tuyển dụng; các tin này đã được bỏ qua.")
    return jobs, notes


def arbeitnow_jobs():
    jobs = []
    for row in fetch_json("https://www.arbeitnow.com/api/job-board-api?page=1")["data"]:
        description = plain(row.get("description", ""))
        if not is_it_job(row.get("title", ""), description):
            continue
        jobs.append({"jd_id": "arbeitnow_" + row["slug"], "jd_title": row["title"],
                     "company": row["company_name"], "jd_text": description,
                     "jd_skills": list(skills_in(row["title"] + "\n" + description)),
                     "location": row.get("location", ""), "country": "", "remote": bool(row.get("remote")),
                     "employment_level": ", ".join(row.get("job_types", [])),
                     "is_entry": bool(ENTRY_TITLE.search(fold(row["title"]))),
                     "apply_url": safe_url(row.get("url", "")),
                     "posted_at": datetime.fromtimestamp(row["created_at"], timezone.utc).isoformat() if row.get("created_at") else "",
                     "source": "Arbeitnow", "source_url": "https://www.arbeitnow.com"})
    return [x for x in jobs if x["apply_url"]], ["Quốc tế: một trang tin gần nhất từ Arbeitnow, chủ yếu châu Âu. Remote không đồng nghĩa được làm từ Việt Nam; kiểm tra ngôn ngữ và quyền làm việc trong tin gốc."]


class JobFeed:
    def __init__(self):
        self.cache = {}
        self.lock = threading.Lock()

    def get(self, market):
        now = time.time()
        with self.lock:
            old = self.cache.get(market)
            if old and now - old["attempted_at"] < (60 if old["stale"] else TTL):
                return {**old, "cached": True}
            try:
                jobs, warnings = (bosch_jobs if market == "vn" else arbeitnow_jobs)()
                result = {"jobs": jobs, "warnings": warnings, "fetched_at": datetime.now(timezone.utc).isoformat(),
                          "stale": False, "cached": False, "attempted_at": time.time()}
            except Exception:
                result = {"jobs": old["jobs"] if old else [], "fetched_at": old["fetched_at"] if old else None,
                          "warnings": ["Chưa cập nhật được nguồn tuyển dụng. Dữ liệu lưu tạm (nếu có) có thể đã cũ; hãy kiểm tra tin gốc."],
                          "stale": True, "cached": bool(old), "attempted_at": time.time()}
            self.cache[market] = result
            return result


def match_jobs(jobs, skills, *, entry_only, keywords=""):
    records = []
    skills = set(normalize_profile_skills(skills))
    for job in jobs:
        if not is_it_job(job["jd_title"], job.get("jd_text", "")):
            continue
        if entry_only and not job["is_entry"]:
            continue
        if keywords and fold(keywords) not in fold(job["jd_title"] + " " + job["location"]):
            continue
        required = set(normalize_profile_skills(job["jd_skills"]))
        matched = required.intersection(skills)
        # Do not pad the requested top-k with zero-evidence matches, or infer
        # technical suitability from English/Agile/Scrum alone.
        if not matched - GENERAL_SKILLS:
            continue
        records.append({**job, "jd_skills": sorted(required), "matched_skills": "; ".join(sorted(matched)),
                        "missing_skills": "; ".join(sorted(required - skills)),
                        "skill_coverage": round(100 * len(matched) / len(required), 1) if required else None,
                        "matched_count": len(matched)})
    # A transparent baseline; not the GNN's score and not a hiring probability.
    return sorted(records, key=lambda x: (-x["matched_count"], -(x["skill_coverage"] or 0), x["jd_id"]))
