"""Evidence-based IT skill/section extraction, Vietnamese and English aliases.

This is a deterministic parser, not a trained language model or an ATS score.
"""
import re
import unicodedata

from .data import SKILL_ALIASES, normalize_skills

SKILLS = tuple("python;javascript;typescript;java;c;c++;c#;.net;asp.net;php;ruby;go;rust;kotlin;swift;dart;html;css;sql;mysql;postgresql;mongodb;redis;sqlite;oracle;react;angular;vue;node.js;express;django;flask;fastapi;spring;laravel;flutter;android;ios;git;github;gitlab;docker;kubernetes;linux;aws;azure;gcp;jenkins;terraform;ansible;ci/cd;rest api;graphql;microservices;oop;data structures;algorithms;unit testing;pytest;junit;selenium;playwright;cypress;postman;manual testing;automation testing;agile;scrum;figma;ui/ux;excel;power bi;tableau;pandas;numpy;scikit-learn;pytorch;tensorflow;machine learning;deep learning;nlp;computer vision;gnn;spark;hadoop;airflow;etl;embedded;matlab;english".split(";"))
# This is the profile/provider vocabulary, not a change to trained graph nodes.
SKILLS += tuple("ruby on rails;next.js;nuxt.js;nestjs;svelte;alpine.js;tailwind css;blade;erb;ejs;openapi;mvc;cqrs;phpunit;minitest;supertest;phpstan;larastan;nginx;github actions;sequelize;prisma;zod;bullmq;socket.io;sidekiq;action cable;jwt;oauth;rbac;webhooks;horizon;reverb;passport;rabbitmq;kafka;jest;vitest;firebase;elasticsearch;networking;it helpdesk;windows;microsoft 365".split(";"))
ALIASES = {
    "học máy": "machine learning", "học sâu": "deep learning", "mạng nơ-ron đồ thị": "gnn",
    "xử lý ngôn ngữ tự nhiên": "nlp", "thị giác máy tính": "computer vision",
    "lập trình hướng đối tượng": "oop", "cấu trúc dữ liệu": "data structures",
    "giải thuật": "algorithms", "kiểm thử thủ công": "manual testing",
    "kiểm thử tự động": "automation testing", "tiếng anh": "english",
    "vue.js": "vue", "spring boot": "spring", "golang": "go", "scikit learn": "scikit-learn",
    "rails": "ruby on rails", "ruby/rails": "ruby on rails", "ror": "ruby on rails",
    "nextjs": "next.js", "next js": "next.js", "nuxtjs": "nuxt.js", "nuxt js": "nuxt.js",
    "nest.js": "nestjs", "nest js": "nestjs", "alpinejs": "alpine.js", "alpine js": "alpine.js",
    "tailwindcss": "tailwind css", "tailwind": "tailwind css", "express.js": "express",
    "socketio": "socket.io", "socket io": "socket.io", "google cloud": "gcp",
    "google cloud platform": "gcp", "amazon web services": "aws", "php unit": "phpunit",
    "github action": "github actions", "open api": "openapi", "swagger": "openapi",
    "json web token": "jwt", "role based access control": "rbac", "webhook": "webhooks",
}
CONTEXTUAL_SKILLS = {
    "passport": r"\b(?:laravel|php|oauth|auth\w*|express|node\.?\s*js)\b",
    "horizon": r"\b(?:laravel|php|redis|queue\w*)\b",
    "reverb": r"\b(?:laravel|php|websocket\w*|redis)\b",
    "blade": r"\b(?:laravel|php|template\w*|tailwind|alpine)\b",
}


def fold(text):
    return "".join(c for c in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(c)).replace("đ", "d")


def term_pattern(term):
    # Tolerate spacing from OCR, but retain token boundaries (Java != JavaScript,
    # C != C++). Never replace arbitrary OCR letters with guessed technologies.
    left = r"(?<![\w#+.])" if fold(term) == "js" else r"(?<![\w#+])"
    return (left + re.escape(fold(term)).replace(r"\ ", r"\s+")
            .replace(r"\.", r"\s*\.\s*").replace("/", r"\s*/\s*") + r"(?![\w#+])")


def normalize_profile_skills(value):
    """Canonicalize manual/provider skill lists without changing old checkpoints."""
    return normalize_skills([ALIASES.get(skill, skill) for skill in normalize_skills(value)])


def skills_in(text):
    text = unicodedata.normalize("NFKC", text)
    found = set()
    folded = fold(text)
    legacy = [(alias, canonical) for alias, canonical in SKILL_ALIASES.items() if canonical in SKILLS]
    for alias, canonical in [*((skill, skill) for skill in SKILLS), *legacy, *ALIASES.items()]:
        if re.search(term_pattern(alias), folded):
            found.add(canonical)
    for skill, context in CONTEXTUAL_SKILLS.items():
        if skill in found and not any(re.search(context, folded[max(0, m.start() - 120):m.end() + 120])
                                      for m in re.finditer(term_pattern(skill), folded)):
            found.discard(skill)
    return normalize_profile_skills(sorted(found))


def project_context(lines):
    """Recover project evidence when an OCR heading is damaged.

    Require a repository URL AND at least two nearby project fields. A profile
    link or an arbitrary 'experience' heading alone is not evidence of projects.
    """
    repo = re.compile(r"\b(?:github\.com|gitlab\.com)/[\w.-]+/[\w.-]+", re.I)
    fields = [r"\b(?:vai tro|role)\b", r"\b(?:cong nghe|technologies|tech stack)\b",
              r"\b(?:pham vi|scope)\b", r"\b(?:quy mo|scale)\b",
              r"\b(?:dong gop|contributions?)\b", r"\b(?:ket qua|results?)\b"]
    for index, line in enumerate(lines):
        if not repo.search(line):
            continue
        nearby = "\n".join(lines[max(0, index - 2):index + 16])
        clean = re.sub(r"[^\w\s]", " ", fold(nearby))
        clean = " ".join(clean.split())
        if sum(bool(re.search(pattern, clean)) for pattern in fields) >= 2:
            return line
    return None


def analyze_profile(text, supplied=None):
    detected = skills_in(text)
    extra = normalize_profile_skills(supplied or [])
    sections = []
    suggestions = []
    rules = [("Học vấn", r"\b(?:education|university|bachelor|hoc van|dai hoc|cao dang)\b"),
             ("Kinh nghiệm", r"\b(?:experience|employment|kinh nghiem)\b"),
             ("Dự án", r"\b(?:projects?|du an)\b"),
             ("Chứng chỉ", r"\b(?:certificates?|certifications?|chung chi)\b")]
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for name, pattern in rules:
        evidence = next((line for line in lines
                         if re.search(pattern, " ".join(re.sub(r"[^\w\s]", " ", fold(line)).split()))), None)
        evidence_type = "text" if evidence else "none"
        if not evidence and name == "Dự án":
            evidence = project_context(lines)
            if evidence:
                evidence = "Có liên kết kho mã cùng các mục mô tả vai trò/công nghệ/phạm vi: " + evidence
                evidence_type = "project_context"
        sections.append({"name": name, "found": evidence is not None, "evidence": (evidence or "")[:260],
                         "evidence_type": evidence_type})
        if not evidence and name != "Chứng chỉ":
            suggestions.append(f"Kiểm tra mục {name.lower()}: chương trình chưa nhận diện được tiêu đề hoặc nội dung liên quan.")
    if not detected:
        suggestions.append("Chưa nhận diện kỹ năng CNTT. Kiểm tra văn bản đã đọc và bổ sung tên công nghệ cụ thể.")
    if not re.search(r"github\.com|gitlab\.com|portfolio", text, re.I):
        suggestions.append("Nếu có, thêm liên kết GitHub hoặc portfolio để minh họa dự án.")
    return {"detected_skills": list(detected), "supplied_skills": list(extra),
            "skills": sorted(set(detected) | set(extra)), "sections": sections, "suggestions": suggestions,
            "method": "Nhận diện từ khóa Việt–Anh, tiêu đề và ngữ cảnh mô tả dự án; cần kiểm tra lại, chưa đánh giá chất lượng nội dung."}
