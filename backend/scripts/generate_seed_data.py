"""Deterministic generator for CareerMatch AI demo job seed dataset (>= 160 jobs).

All listings are explicitly marked `is_demo_data: true` and `source: "demo_seed"`.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

COMPANIES = [
    {"name": "Kestrel Systems", "industry": "Cloud Infrastructure", "company_stage": "series-b", "headquarters": "Bangalore", "website": "https://demo.careermatch.local/companies/kestrel-systems"},
    {"name": "VerveGrid AI", "industry": "Applied AI", "company_stage": "series-a", "headquarters": "Bangalore", "website": "https://demo.careermatch.local/companies/vervegrid-ai"},
    {"name": "Nirmaan FinTech", "industry": "Financial Infrastructure", "company_stage": "growth", "headquarters": "Mumbai", "website": "https://demo.careermatch.local/companies/nirmaan-fintech"},
    {"name": "Aranya Data Labs", "industry": "Data Platforms", "company_stage": "series-a", "headquarters": "Hyderabad", "website": "https://demo.careermatch.local/companies/aranya-data"},
    {"name": "Sutra Silicon & Robotics", "industry": "Embedded & Edge AI", "company_stage": "series-b", "headquarters": "Bangalore", "website": "https://demo.careermatch.local/companies/sutra-silicon"},
    {"name": "Daksh Logistics Tech", "industry": "Supply Chain SaaS", "company_stage": "growth", "headquarters": "Gurgaon", "website": "https://demo.careermatch.local/companies/daksh-logistics"},
    {"name": "Prana Health Analytics", "industry": "HealthTech", "company_stage": "seed", "headquarters": "Delhi", "website": "https://demo.careermatch.local/companies/prana-health"},
    {"name": "AetherCompute", "industry": "Developer Tools", "company_stage": "series-a", "headquarters": "Remote", "website": "https://demo.careermatch.local/companies/aethercompute"},
    {"name": "IndusPay Core", "industry": "Payments", "company_stage": "enterprise", "headquarters": "Pune", "website": "https://demo.careermatch.local/companies/induspay"},
    {"name": "Talaash Search Works", "industry": "Search & Information Retrieval", "company_stage": "seed", "headquarters": "Delhi", "website": "https://demo.careermatch.local/companies/talaash-search"},
    {"name": "MeghCloud Platforms", "industry": "Enterprise SaaS", "company_stage": "enterprise", "headquarters": "Chennai", "website": "https://demo.careermatch.local/companies/meghcloud"},
    {"name": "Navik Autonomous", "industry": "Autonomous Systems", "company_stage": "series-b", "headquarters": "Noida", "website": "https://demo.careermatch.local/companies/navik"},
]

ROLE_TEMPLATES = [
    {
        "category": "backend",
        "titles": [
            "Backend Software Engineer",
            "Python Backend Engineer",
            "Backend Engineering Intern",
            "Junior Backend Developer (PostgreSQL)",
            "API Platform Engineer",
        ],
        "skills_pool": [
            ["Python", "FastAPI", "PostgreSQL", "Docker", "Redis"],
            ["Python", "SQL", "PostgreSQL", "REST API", "Git"],
            ["Go", "PostgreSQL", "Docker", "Kubernetes", "gRPC"],
            ["Java", "Spring Boot", "PostgreSQL", "Kafka", "Redis"],
            ["Node.js", "TypeScript", "PostgreSQL", "SQL", "Docker"],
        ],
        "description": "Design, build, and maintain reliable backend microservices, relational schemas, and low-latency APIs powering core product workflows.",
        "responsibilities": [
            "Develop well-tested REST and streaming APIs with strong input validation and observability.",
            "Design normalized PostgreSQL schemas, write efficient SQL queries, and optimize indexes.",
            "Collaborate with product and infrastructure engineers to ship production services reliably.",
        ],
        "requirements": [
            "Strong foundation in data structures, algorithms, and relational database modeling.",
            "Experience building HTTP APIs and writing automated unit and integration tests.",
            "Familiarity with Linux, Git workflows, and containerized local development.",
        ],
    },
    {
        "category": "ai_ml",
        "titles": [
            "AI Engineering Intern",
            "Junior AI Engineer (LLMs & RAG)",
            "Machine Learning Engineer",
            "Applied NLP & Retrieval Engineer",
            "LLM Evaluation & Agent Engineer",
        ],
        "skills_pool": [
            ["Python", "PyTorch", "LLMs", "RAG", "Vector Databases"],
            ["Python", "FastAPI", "LLMs", "PostgreSQL", "Embeddings"],
            ["Python", "NLP", "Sentence Transformers", "BM25", "SQL"],
            ["Python", "PyTorch", "Transformers", "Docker", "Evaluation"],
            ["Python", "LangGraph", "Tool Calling", "FastAPI", "Redis"],
        ],
        "description": "Build grounded LLM workflows, semantic retrieval pipelines, hybrid search rankers, and automated evaluation suites for production AI assistants.",
        "responsibilities": [
            "Implement hybrid retrieval combining BM25 lexical matching with dense vector embeddings.",
            "Build structured tool-calling agents with strict schema validation and safety guardrails.",
            "Design offline evaluation benchmarks measuring Precision@K, MRR, NDCG, and groundedness.",
        ],
        "requirements": [
            "Hands-on Python experience with embeddings, vector search, or modern NLP libraries.",
            "Understanding of retrieval evaluation metrics and prompt-injection mitigations.",
            "Ability to ship clean, testable backend services around ML models.",
        ],
    },
    {
        "category": "ece_graduate",
        "titles": [
            "Graduate Software Engineer (ECE Welcome)",
            "Embedded & Systems Software Engineer",
            "C++ Systems Engineer (Fresher Friendly)",
            "Edge AI & Signal Processing Software Engineer",
            "Firmware & Linux Systems Intern",
        ],
        "skills_pool": [
            ["C++", "Python", "Linux", "Embedded Systems", "Git"],
            ["C++", "C", "RTOS", "Embedded Linux", "Debugging"],
            ["Python", "C++", "Signal Processing", "Linux", "SQL"],
            ["C++", "Networking", "Linux", "Docker", "CMake"],
            ["Python", "C++", "Computer Architecture", "Git", "Testing"],
        ],
        "description": "Bridge hardware-adjacent systems and modern software engineering across telemetry ingestion, C++ runtime services, and embedded Linux tooling. Electronics & Communication (ECE) graduates strongly encouraged.",
        "responsibilities": [
            "Develop high-reliability C++ and Python modules for device telemetry and systems control.",
            "Profile memory and CPU bottlenecks on Linux targets and write deterministic test harnesses.",
            "Partner with hardware and cloud teams to stream structured diagnostics into backend pipelines.",
        ],
        "requirements": [
            "B.Tech/B.E. in ECE, CSE, or related engineering discipline (fresh graduates welcome).",
            "Solid grasp of C++, Python, operating systems concepts, and Linux CLI tooling.",
            "Coursework or projects in embedded systems, networking, or signal processing.",
        ],
    },
    {
        "category": "frontend",
        "titles": [
            "Frontend Engineer (React & TypeScript)",
            "Product UI Engineer",
            "Frontend Engineering Intern",
            "Design Systems & React Developer",
        ],
        "skills_pool": [
            ["React", "TypeScript", "Tailwind CSS", "HTML", "CSS"],
            ["React", "TypeScript", "TanStack Query", "Accessibility", "Vite"],
            ["TypeScript", "React", "REST API", "Testing", "CSS"],
        ],
        "description": "Craft fast, accessible, information-dense web interfaces with React, TypeScript, semantic HTML, and thoughtful keyboard-first ergonomics.",
        "responsibilities": [
            "Build responsive, accessible views with semantic HTML, keyboard navigation, and clean state management.",
            "Integrate streaming APIs and structured search filters with optimistic UI updates.",
            "Write Playwright end-to-end tests covering critical user flows.",
        ],
        "requirements": [
            "Proficiency in React, TypeScript, modern CSS, and component architecture.",
            "Care for visual hierarchy, accessibility standards, and responsive layouts.",
        ],
    },
    {
        "category": "fullstack",
        "titles": [
            "Full-Stack Software Engineer",
            "Product Software Engineer (Python + React)",
            "Full-Stack Engineering Intern",
            "Founding Full-Stack Engineer",
        ],
        "skills_pool": [
            ["Python", "FastAPI", "React", "TypeScript", "PostgreSQL"],
            ["TypeScript", "Node.js", "React", "PostgreSQL", "Docker"],
            ["Python", "SQL", "React", "Tailwind CSS", "Git"],
        ],
        "description": "Own end-to-end product slices from PostgreSQL schema migrations and FastAPI services to polished React TypeScript interfaces.",
        "responsibilities": [
            "Deliver full vertical features across API endpoints, database models, and React UI.",
            "Maintain automated backend and browser tests for core product workflows.",
            "Debug performance issues across SQL queries, API latency, and frontend rendering.",
        ],
        "requirements": [
            "Comfort working across Python or Node.js backends, SQL databases, and React.",
            "Strong debugging instincts and clear written communication.",
        ],
    },
    {
        "category": "data",
        "titles": [
            "Data Engineer",
            "Junior Data Platform Engineer",
            "Analytics & ETL Pipeline Intern",
            "Streaming Data Engineer",
        ],
        "skills_pool": [
            ["Python", "SQL", "PostgreSQL", "ETL", "Airflow"],
            ["Python", "SQL", "Spark", "Docker", "Data Modeling"],
            ["SQL", "Python", "dbt", "PostgreSQL", "Kafka"],
        ],
        "description": "Build idempotent ingestion pipelines, deduplication jobs, and clean analytical schemas that power search and recommendation systems.",
        "responsibilities": [
            "Develop idempotent batch and streaming ingestion jobs with schema validation.",
            "Model normalized PostgreSQL tables and monitor data quality checks.",
            "Optimize SQL transformations and pipeline observability.",
        ],
        "requirements": [
            "Strong SQL and Python data-processing fundamentals.",
            "Understanding of relational modeling, deduplication, and incremental loads.",
        ],
    },
    {
        "category": "devops",
        "titles": [
            "DevOps & Platform Engineer",
            "Junior Site Reliability Engineer",
            "Cloud Infrastructure Intern",
        ],
        "skills_pool": [
            ["Docker", "Kubernetes", "Linux", "Terraform", "CI/CD"],
            ["Docker", "GitHub Actions", "PostgreSQL", "Python", "Linux"],
            ["AWS", "Docker", "Terraform", "Prometheus", "Linux"],
        ],
        "description": "Automate reproducible container deployments, database backups, observability dashboards, and CI/CD pipelines.",
        "responsibilities": [
            "Maintain Docker Compose and Kubernetes deployment manifests with health probes.",
            "Build automated test, security scan, and release pipelines in GitHub Actions.",
            "Monitor database connection pools, latency percentiles, and error budgets.",
        ],
        "requirements": [
            "Practical experience with Linux, Docker containers, and CI/CD automation.",
            "Basic scripting in Python or Bash and familiarity with networking.",
        ],
    },
]

LOCATIONS = [
    ("Bangalore", "hybrid"),
    ("Delhi", "hybrid"),
    ("Bangalore", "on-site"),
    ("Remote", "remote"),
    ("Gurgaon", "hybrid"),
    ("Hyderabad", "on-site"),
    ("Pune", "hybrid"),
    ("Noida", "on-site"),
    ("Mumbai", "hybrid"),
    ("Chennai", "on-site"),
    ("Delhi", "remote"),
    ("Remote", "remote"),
]


def build_seed_jobs(count: int = 168) -> list[dict]:
    base_time = datetime(2026, 12, 7, 10, 0, 0, tzinfo=timezone.utc)
    jobs: list[dict] = []

    for idx in range(count):
        template = ROLE_TEMPLATES[idx % len(ROLE_TEMPLATES)]
        company = COMPANIES[(idx * 5 + 3) % len(COMPANIES)]
        title_base = template["titles"][idx % len(template["titles"])]
        skills = list(template["skills_pool"][idx % len(template["skills_pool"])])
        loc, work_mode = LOCATIONS[(idx * 7 + 1) % len(LOCATIONS)]

        is_intern = "Intern" in title_base
        is_grad = "Graduate" in title_base or "Fresher" in title_base or "Junior" in title_base

        if is_intern:
            employment_type = "internship"
            exp_req = 0.0
            exp_level = "intern"
            salary_min = 25000 + (idx % 5) * 5000
            salary_max = salary_min + 15000
            currency = "INR"
        elif is_grad:
            employment_type = "full-time"
            exp_req = 0.0 if idx % 2 == 0 else 1.0
            exp_level = "fresher" if exp_req == 0.0 else "junior"
            salary_min = 700000 + (idx % 6) * 150000
            salary_max = salary_min + 350000
            currency = "INR"
        else:
            employment_type = "contract" if idx % 19 == 0 else "full-time"
            exp_choices = [0.0, 1.0, 2.0, 3.0, 4.0]
            exp_req = exp_choices[idx % len(exp_choices)]
            exp_level = (
                "fresher" if exp_req == 0 else "junior" if exp_req <= 1.5 else "mid"
            )
            salary_min = 900000 + int(exp_req) * 400000 + (idx % 4) * 100000
            salary_max = salary_min + 500000
            currency = "INR"

        # Deliberately omit salary on ~15% of listings to verify explicit null handling
        if idx % 7 == 0:
            salary_min = None
            salary_max = None
            currency = None

        # Enrich title with domain nuance occasionally so listings feel distinct
        focus_tags = [
            "Core Platform",
            "Search & Ranking",
            "Distributed Systems",
            "Developer Experience",
            "Applied Intelligence",
            "Realtime Telemetry",
        ]
        focus = focus_tags[idx % len(focus_tags)]
        full_title = (
            title_base if idx % 3 == 0 else f"{title_base} — {focus}"
        )

        # Add extra domain skill variations for richer matching
        if template["category"] == "backend" and idx % 4 == 0 and "SQL" not in skills:
            skills.append("SQL")
        if template["category"] == "ai_ml" and idx % 3 == 0 and "Python" not in skills:
            skills.append("Python")
        if template["category"] == "ece_graduate" and "ECE" not in skills and idx % 2 == 0:
            skills.append("ECE")

        posted_at = (base_time - timedelta(days=idx % 45, hours=(idx * 3) % 24)).isoformat()

        jobs.append(
            {
                "source": "demo_seed",
                "external_id": f"DEMO-{idx + 1:04d}",
                "is_demo_data": True,
                "title": full_title,
                "company": company,
                "description": (
                    f"[DEMO LISTING] {template['description']} "
                    f"Team focus: {focus} at {company['name']} ({company['industry']}, {company['company_stage']}). "
                    f"Primary stack includes {', '.join(skills)}."
                ),
                "responsibilities": template["responsibilities"],
                "requirements": template["requirements"],
                "location": loc,
                "employment_type": employment_type,
                "work_mode": work_mode,
                "experience_required": exp_req,
                "experience_level": exp_level,
                "salary_min": salary_min,
                "salary_max": salary_max,
                "salary_currency": currency,
                "original_url": f"https://demo.careermatch.local/jobs/DEMO-{idx + 1:04d}",
                "skills": skills,
                "posted_at": posted_at,
            }
        )

    return jobs


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    out_path = root / "data" / "seed" / "jobs_seed.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    jobs = build_seed_jobs(168)
    out_path.write_text(json.dumps(jobs, indent=2), encoding="utf-8")
    print(f"Generated {len(jobs)} deterministic demo jobs at {out_path}")


if __name__ == "__main__":
    main()
