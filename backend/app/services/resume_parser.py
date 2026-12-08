from __future__ import annotations

import io
import re

from pypdf import PdfReader

from app.schemas.profile import ResumeExtractionPreview

MAX_RESUME_BYTES = 5 * 1024 * 1024  # 5 MB

KNOWN_SKILLS_VOCAB = [
    "Python",
    "C++",
    "C",
    "Java",
    "Go",
    "TypeScript",
    "JavaScript",
    "SQL",
    "PostgreSQL",
    "FastAPI",
    "React",
    "Tailwind CSS",
    "Node.js",
    "Docker",
    "Kubernetes",
    "Redis",
    "Git",
    "Linux",
    "PyTorch",
    "Transformers",
    "LLMs",
    "RAG",
    "NLP",
    "BM25",
    "AWS",
    "Terraform",
    "CI/CD",
    "GitHub Actions",
    "Embedded Systems",
    "RTOS",
    "Signal Processing",
    "Kafka",
    "Spark",
    "Airflow",
    "HTML",
    "CSS",
]


def extract_resume_preview(filename: str, content: bytes) -> ResumeExtractionPreview:
    """Safely extract text and structured candidate fields from a PDF resume.

    Treats extracted text strictly as untrusted data and only surfaces skills,
    degree hints, and graduation years explicitly present in the PDF text.
    """
    if len(content) > MAX_RESUME_BYTES:
        raise ValueError("Resume PDF exceeds 5 MB size limit.")
    if not content.startswith(b"%PDF"):
        raise ValueError("Uploaded file is not a valid PDF document.")

    reader = PdfReader(io.BytesIO(content))
    pages_text: list[str] = []
    for page in reader.pages[:10]:
        pages_text.append(page.extract_text() or "")
    raw_text = "\n".join(pages_text).strip()

    warnings: list[str] = []
    if not raw_text:
        warnings.append("No extractable text found in PDF (it may be a scanned image).")

    lower = raw_text.lower()
    extracted_skills: list[str] = []
    for skill in KNOWN_SKILLS_VOCAB:
        pattern = r"(?<![a-z0-9])" + re.escape(skill.lower()) + r"(?![a-z0-9])"
        if re.search(pattern, lower):
            extracted_skills.append(skill)

    grad_match = re.search(r"\b(202[0-9]|203[0-5])\b", raw_text)
    grad_year = int(grad_match.group(1)) if grad_match else None

    edu_line = None
    degree_field = None
    for line in raw_text.splitlines():
        l_low = line.lower()
        if any(k in l_low for k in ("b.tech", "b.e.", "bachelor", "m.tech", "master", "university", "institute")):
            edu_line = " ".join(line.split())[:220]
            if "ece" in l_low or "electronics" in l_low:
                degree_field = "ECE"
            elif "computer" in l_low or "cse" in l_low:
                degree_field = "CSE"
            break

    warnings.append("Please review and confirm extracted fields before saving to your profile.")

    return ResumeExtractionPreview(
        filename=filename,
        raw_text_preview=raw_text[:1500],
        extracted_education=edu_line,
        extracted_degree_field=degree_field,
        extracted_graduation_year=grad_year,
        extracted_skills=extracted_skills,
        extracted_projects=[],
        warnings=warnings,
    )
