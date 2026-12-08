from __future__ import annotations

from sqlalchemy import func, select

from app.ingestion.pipeline import ingest_job_records
from app.models.job import Job


def _register_and_headers(client, email: str, name: str = "Test Candidate") -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!", "full_name": name},
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_idempotent_ingestion_and_hash_change(db_session):
    base_record = {
        "source": "ingest_test",
        "external_id": "ING-001",
        "title": "Python Backend Engineer",
        "company": {"name": "IngestCo"},
        "description": "Build FastAPI services with PostgreSQL.",
        "location": "Bangalore",
        "employment_type": "full-time",
        "work_mode": "hybrid",
        "experience_required": 1.0,
        "skills": ["Python", "FastAPI", "PostgreSQL"],
    }

    run1 = ingest_job_records(db_session, [base_record], source_label="ingest_test")
    assert run1.records_inserted == 1
    assert run1.embeddings_computed == 1

    # Re-ingest identical record -> skipped, zero embeddings recomputed, no duplicates
    run2 = ingest_job_records(db_session, [base_record], source_label="ingest_test")
    assert run2.records_inserted == 0
    assert run2.records_updated == 0
    assert run2.records_skipped == 1
    assert run2.embeddings_computed == 0

    count = db_session.scalar(
        select(func.count(Job.id)).where(Job.source == "ingest_test", Job.external_id == "ING-001")
    )
    assert count == 1

    # Change description -> content_hash changes -> updated and embedding recomputed
    modified = dict(base_record)
    modified["description"] = "Build distributed FastAPI and Redis pipelines with PostgreSQL."
    run3 = ingest_job_records(db_session, [modified], source_label="ingest_test")
    assert run3.records_updated == 1
    assert run3.embeddings_computed == 1


def test_filtering_pagination_and_vector_search(client, db_session):
    records = [
        {
            "source": "api_test",
            "external_id": f"API-{i}",
            "title": "Remote AI Engineering Intern" if i < 3 else "On-site Java Developer",
            "company": {"name": f"Comp{i}"},
            "description": "Python LLM RAG evaluation pipeline" if i < 3 else "Enterprise Java Spring Boot",
            "location": "Remote" if i < 3 else "Mumbai",
            "employment_type": "internship" if i < 3 else "full-time",
            "work_mode": "remote" if i < 3 else "on-site",
            "experience_required": 0.0 if i < 3 else 3.0,
            "skills": ["Python", "LLMs"] if i < 3 else ["Java", "Spring Boot"],
        }
        for i in range(6)
    ]
    ingest_job_records(db_session, records, source_label="api_test")

    headers = _register_and_headers(client, "searcher@example.com")

    # Pagination
    page1 = client.get("/api/v1/jobs?limit=2&offset=0", headers=headers)
    assert page1.status_code == 200
    assert len(page1.json()["items"]) == 2
    assert page1.json()["next_cursor"] == 2

    # Filtered hybrid search
    srch = client.post(
        "/api/v1/search",
        headers=headers,
        json={"query": "AI LLM internship", "mode": "hybrid", "work_mode": "remote", "limit": 5},
    )
    assert srch.status_code == 200
    items = srch.json()["items"]
    assert len(items) >= 1
    assert all(it["work_mode"] == "remote" for it in items)

    # Semantic search
    sem = client.post(
        "/api/v1/search",
        headers=headers,
        json={"query": "language models", "mode": "semantic", "limit": 5},
    )
    assert sem.status_code == 200
    assert len(sem.json()["items"]) >= 1


def test_profile_saved_jobs_applications_and_isolation(client, db_session):
    headers_a = _register_and_headers(client, "alice@example.com", "Alice")
    headers_b = _register_and_headers(client, "bob@example.com", "Bob")

    # Unauthorized request blocked when DEMO_MODE=false
    unauth = client.get("/api/v1/profile")
    assert unauth.status_code == 401

    # Update profile skills for Alice -> affects ranking
    upd = client.put(
        "/api/v1/profile",
        headers=headers_a,
        json={"skills": ["Python", "LLMs"], "experience_years": 0.5, "degree_field": "ECE"},
    )
    assert upd.status_code == 200
    assert "Python" in upd.json()["skills"]

    jobs_resp = client.get("/api/v1/jobs?limit=1", headers=headers_a)
    job_id = jobs_resp.json()["items"][0]["id"]

    # Save job & track application
    save_resp = client.post("/api/v1/saved-jobs", headers=headers_a, json={"job_id": job_id})
    assert save_resp.status_code == 201

    app_resp = client.post(
        "/api/v1/applications",
        headers=headers_a,
        json={"job_id": job_id, "status": "applied", "notes": "Submitted portfolio link"},
    )
    assert app_resp.status_code == 201
    app_id = app_resp.json()["id"]

    # Bob cannot update Alice's application
    bob_patch = client.patch(
        f"/api/v1/applications/{app_id}",
        headers=headers_b,
        json={"status": "offer"},
    )
    assert bob_patch.status_code == 404

    # User-scoped memory isolation
    mem_a = client.post(
        "/api/v1/memory",
        headers=headers_a,
        json={"category": "preference", "content": "Alice prefers Bangalore startups"},
    )
    assert mem_a.status_code == 201
    mem_id = mem_a.json()["id"]

    bob_mems = client.get("/api/v1/memory", headers=headers_b).json()
    assert all(m["id"] != mem_id for m in bob_mems)

    bob_del = client.delete(f"/api/v1/memory/{mem_id}", headers=headers_b)
    assert bob_del.status_code == 404
