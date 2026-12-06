import pytest

from cvjd_gnn.jobs import JobFeed, arbeitnow_jobs, bosch_jobs, is_it_job, match_jobs, safe_url


def test_provider_mapping_and_no_cv_sent(monkeypatch):
    called = []
    def fetch(url):
        called.append(url)
        if "/postings/123" in url:
            return {"name": "Software Intern", "applyUrl": "https://jobs.smartrecruiters.com/example/123",
                    "jobAd": {"sections": {"jobDescription": {"text": "<p>Build APIs.</p>"},
                                           "qualifications": {"text": "<p>Python and SQL</p>"}}}}
        return {"totalFound": 1, "content": [{"id": "123", "name": "Software Intern", "location": {"country": "vn"}, "company": {"name": "Example"}}]}
    monkeypatch.setattr("cvjd_gnn.jobs.fetch_json", fetch)
    jobs, _ = bosch_jobs()
    assert jobs[0]["jd_skills"] == ["python", "sql"]
    assert jobs[0]["company"] == "Example" and jobs[0]["is_entry"]
    assert len(called) == 2 and all("cv" not in u for u in called)
    matched = match_jobs(jobs, ["python"], entry_only=True)
    assert matched[0]["skill_coverage"] == 50 and matched[0]["missing_skills"] == "sql"
    assert match_jobs(jobs, ["python"], entry_only=True, keywords="Hanoi") == []


def test_cache_expiry_and_failure_preserve_old_timestamp(monkeypatch):
    calls = []
    def provider():
        calls.append(1)
        return [{"jd_id": "one"}], []
    monkeypatch.setattr("cvjd_gnn.jobs.bosch_jobs", provider)
    feed = JobFeed()
    original = feed.get("vn")
    assert feed.get("vn")["cached"] and len(calls) == 1
    feed.cache["vn"]["attempted_at"] = 0
    def offline():
        raise OSError("offline")
    monkeypatch.setattr("cvjd_gnn.jobs.bosch_jobs", offline)
    stale = feed.get("vn")
    assert stale["stale"] and stale["fetched_at"] == original["fetched_at"]
    assert stale["jobs"] == original["jobs"]
    fresh = JobFeed().get("vn")
    assert fresh["jobs"] == [] and fresh["fetched_at"] is None


def test_international_source_does_not_claim_remote_means_vietnam(monkeypatch):
    monkeypatch.setattr("cvjd_gnn.jobs.fetch_json", lambda url: {"data": [{"slug": "1", "title": "Junior Developer", "company_name": "Example", "location": "Berlin", "remote": True, "description": "<p>Python</p><script>unsafe</script>", "url": "https://www.arbeitnow.com/jobs/1", "created_at": 1700000000}]})
    jobs, notes = arbeitnow_jobs()
    assert jobs[0]["country"] == "" and jobs[0]["remote"]
    assert "unsafe" not in jobs[0]["jd_text"]
    assert notes and safe_url("javascript:alert(1)") == ""


@pytest.mark.parametrize("title,text,expected", [
    ("HR Intern (Learning & Development)", "English, Excel; work with software teams", False),
    ("Testing & Validation Intern (Mechanical)", "Python scripts, Excel", False),
    ("Business Development Intern", "Sell cloud software to IT clients", False),
    ("IT Recruiter", "Recruit Python developers", False),
    ("Software Sales Executive", "JavaScript platform", False),
    ("Data Entry Intern", "Excel", False),
    ("QA Intern", "Food quality documentation in Excel", False),
    ("Junior Developer", "Node.js", True),
    ("Software Testing Intern", "Test applications", True),
    ("QA Intern", "Test web APIs with Playwright", True),
    ("Data Scientist Marketing", "SQL and Python analytics", True),
    ("Machine Learning Development Engineer", "PyTorch", True),
    ("Embedded Software Engineer - Mechanical Interfaces", "C++", True),
    ("Software Developer for HR platform", "Ruby on Rails", True),
    ("Thực tập lập trình Backend", "PHP Laravel", True),
])
def test_it_scope_is_about_occupation_not_generic_words(title, text, expected):
    assert is_it_job(title, text) is expected


def test_live_matches_do_not_pad_top_k_with_unrelated_or_zero_skill_jobs():
    def job(key, title, skills):
        return {"jd_id": key, "jd_title": title, "jd_skills": skills, "jd_text": "",
                "is_entry": True, "location": "Hanoi"}
    jobs = [job("hr", "HR Intern (Learning & Development)", ["excel", "english"]),
            job("mechanical", "Testing & Validation Intern (Mechanical)", ["python"]),
            job("ruby", "Ruby Developer Intern", ["Rails", "NextJS", "english"]),
            job("java", "Java Developer Intern", ["java", "english"])]
    result = match_jobs(jobs, ["Ruby on Rails", "Next JS", "english"], entry_only=True)
    assert [r["jd_id"] for r in result] == ["ruby"]
    assert result[0]["matched_skills"] == "english; next.js; ruby on rails"
    assert match_jobs(jobs, ["english"], entry_only=True) == []
    assert match_jobs(jobs, [], entry_only=True) == []


def test_bosch_ambiguous_roles_are_checked_after_reading_description(monkeypatch):
    calls = []
    def fetch(url):
        calls.append(url)
        if "/postings/" in url:
            return {"name": "QA Intern", "applyUrl": "https://example.org/jobs/123",
                    "jobAd": {"sections": {"qualifications": {"text": "Food quality, English and Excel"}}}}
        return {"totalFound": 2, "content": [{"id": "123", "name": "QA Intern"},
                                              {"id": "124", "name": "HR Intern (Learning & Development)"}]}
    monkeypatch.setattr("cvjd_gnn.jobs.fetch_json", fetch)
    jobs, _ = bosch_jobs()
    assert jobs == []  # Successfully fetched but outside IT; not a network error.
    assert len(calls) == 2 and not any("/124" in url for url in calls)


def test_job_title_technologies_are_kept_even_when_requirements_are_generic(monkeypatch):
    def fetch(url):
        if "/postings/123" in url:
            return {"name": "Next.js Developer Intern", "applyUrl": "https://example.org/jobs/123",
                    "jobAd": {"sections": {"qualifications": {"text": "English"},
                                           "jobDescription": {"text": "Build APIs with Ruby on Rails."}}}}
        return {"totalFound": 1, "content": [{"id": "123", "name": "Next.js Developer Intern"}]}
    monkeypatch.setattr("cvjd_gnn.jobs.fetch_json", fetch)
    jobs, _ = bosch_jobs()
    assert {"next.js", "ruby on rails"} <= set(jobs[0]["jd_skills"])
