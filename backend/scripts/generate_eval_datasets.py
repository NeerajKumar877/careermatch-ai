"""Generate independent ground-truth retrieval evaluation dataset (32 queries) from seed metadata."""
from __future__ import annotations

import json
from pathlib import Path

QUERY_SPECS = [
    ("Q01", "Python backend internship for freshers", {"employment_type": "internship"}, ["python", "backend"], ["intern", "sql", "fastapi"]),
    ("Q02", "AI engineering role involving LLMs and RAG", {}, ["llm", "rag", "ai"], ["python", "pytorch", "vector"]),
    ("Q03", "Remote software engineering internship", {"work_mode": "remote", "employment_type": "internship"}, ["intern"], ["python", "react", "c++"]),
    ("Q04", "Junior PostgreSQL backend developer", {}, ["postgresql", "backend"], ["sql", "python", "java"]),
    ("Q05", "C++ systems role with low experience requirements", {"max_experience": 1.0}, ["c++"], ["linux", "embedded", "ece"]),
    ("Q06", "Software engineering jobs for ECE graduate", {}, ["ece"], ["c++", "embedded", "python"]),
    ("Q07", "React TypeScript frontend engineer", {}, ["react", "typescript", "frontend"], ["tailwind", "vite"]),
    ("Q08", "Full-stack engineer Python FastAPI React", {}, ["python", "react", "full-stack"], ["fastapi", "postgresql"]),
    ("Q09", "Machine learning engineer PyTorch NLP", {}, ["pytorch", "nlp", "machine learning"], ["transformers", "python"]),
    ("Q10", "Data engineer SQL ETL Airflow", {}, ["data engineer", "sql"], ["etl", "airflow", "postgresql"]),
    ("Q11", "DevOps engineer Docker Kubernetes Terraform", {}, ["docker", "kubernetes", "devops"], ["terraform", "linux"]),
    ("Q12", "Backend jobs in Bangalore", {"location": "Bangalore"}, ["backend"], ["python", "go", "postgresql"]),
    ("Q13", "Jobs in Delhi for freshers", {"location": "Delhi", "max_experience": 0.5}, [], ["python", "c++", "sql"]),
    ("Q14", "Remote AI engineering internship", {"work_mode": "remote", "employment_type": "internship"}, ["ai", "intern"], ["python", "llm"]),
    ("Q15", "Embedded Linux and RTOS firmware engineer", {}, ["embedded", "rtos", "linux"], ["c++", "c"]),
    ("Q16", "Go microservices backend engineer with gRPC", {}, ["go", "grpc"], ["kubernetes", "postgresql"]),
    ("Q17", "Java Spring Boot Kafka backend developer", {}, ["java", "spring boot"], ["kafka", "postgresql"]),
    ("Q18", "Node.js TypeScript backend API engineer", {}, ["node.js", "typescript"], ["postgresql", "docker"]),
    ("Q19", "Hybrid full-stack roles in Gurgaon", {"location": "Gurgaon", "work_mode": "hybrid"}, ["full-stack"], ["react", "python"]),
    ("Q20", "Site reliability engineer AWS Terraform", {}, ["aws", "terraform"], ["linux", "docker"]),
    ("Q21", "Applied NLP search and BM25 retrieval engineer", {}, ["nlp", "bm25"], ["sentence transformers", "python"]),
    ("Q22", "LLM evaluation and tool calling agent engineer", {}, ["llm", "tool calling"], ["evaluation", "fastapi"]),
    ("Q23", "Data platform engineer Spark and Kafka", {}, ["spark", "kafka", "data"], ["sql", "python"]),
    ("Q24", "Frontend accessibility and design systems developer", {}, ["accessibility", "react"], ["typescript", "css"]),
    ("Q25", "Edge AI signal processing engineer", {}, ["signal processing", "c++"], ["python", "ece"]),
    ("Q26", "FastAPI Redis PostgreSQL backend engineer", {}, ["fastapi", "redis", "postgresql"], ["python", "docker"]),
    ("Q27", "Cloud infrastructure internship CI/CD", {"employment_type": "internship"}, ["ci/cd", "docker"], ["linux", "github actions"]),
    ("Q28", "Hyderabad data and backend opportunities", {"location": "Hyderabad"}, ["data", "backend"], ["sql", "python"]),
    ("Q29", "Pune software engineering roles", {"location": "Pune"}, [], ["java", "python", "react"]),
    ("Q30", "Streaming data pipeline engineer dbt PostgreSQL", {}, ["dbt", "postgresql"], ["sql", "kafka"]),
    ("Q31", "Graduate engineer CMake networking Linux", {}, ["cmake", "networking", "linux"], ["c++"]),
    ("Q32", "Founding full-stack product engineer", {}, ["full-stack", "product"], ["react", "python", "typescript"]),
]


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    jobs = json.loads((root / "data" / "seed" / "jobs_seed.json").read_text(encoding="utf-8"))

    queries_out = []
    for qid, qtext, filters, must_terms, bonus_terms in QUERY_SPECS:
        graded: dict[str, int] = {}
        for job in jobs:
            # Enforce hard filter consistency in independent relevance labeling
            if filters.get("location") and filters["location"].lower() not in job["location"].lower():
                continue
            if filters.get("work_mode") and filters["work_mode"].lower() != job["work_mode"].lower():
                continue
            if filters.get("employment_type") and filters["employment_type"].lower() != job["employment_type"].lower():
                continue
            if filters.get("max_experience") is not None and job["experience_required"] > filters["max_experience"]:
                continue

            haystack = " ".join(
                [
                    job["title"],
                    job["description"],
                    " ".join(job["skills"]),
                    " ".join(job.get("requirements", [])),
                ]
            ).lower()

            must_hits = sum(1 for t in must_terms if t in haystack)
            bonus_hits = sum(1 for t in bonus_terms if t in haystack)

            if must_terms:
                if must_hits == len(must_terms) and bonus_hits >= 1:
                    graded[job["external_id"]] = 2
                elif must_hits >= max(1, len(must_terms) - 1) and (must_hits + bonus_hits) >= 2:
                    graded[job["external_id"]] = 1
            else:
                if bonus_hits >= 2:
                    graded[job["external_id"]] = 2
                elif bonus_hits >= 1:
                    graded[job["external_id"]] = 1

        # Keep top 20 relevant labels per query to keep judgments crisp
        sorted_rel = dict(sorted(graded.items(), key=lambda kv: (-kv[1], kv[0]))[:20])
        queries_out.append(
            {
                "id": qid,
                "query": qtext,
                "filters": filters,
                "graded_relevance": sorted_rel,
            }
        )

    out_path = root / "data" / "evaluations" / "retrieval_eval.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps({"dataset_name": "retrieval_eval_v1", "queries": queries_out}, indent=2),
        encoding="utf-8",
    )
    print(f"Wrote {len(queries_out)} evaluation queries to {out_path}")


if __name__ == "__main__":
    main()
