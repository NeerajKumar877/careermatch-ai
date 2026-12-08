from __future__ import annotations

import argparse

from app.core.database import SessionLocal
from app.ingestion.pipeline import ingest_seed_dataset, seed_demo_user


def main() -> None:
    parser = argparse.ArgumentParser(description="CareerMatch AI Job Ingestion CLI")
    parser.add_argument("--seed", action="store_true", help="Ingest bundled demo seed dataset and demo user")
    args = parser.parse_args()

    with SessionLocal() as db:
        seed_demo_user(db)
        if args.seed:
            run = ingest_seed_dataset(db)
            print(
                f"Ingestion run #{run.id}: status={run.status}, fetched={run.records_fetched}, "
                f"inserted={run.records_inserted}, updated={run.records_updated}, "
                f"skipped={run.records_skipped}, embeddings={run.embeddings_computed}"
            )


if __name__ == "__main__":
    main()
