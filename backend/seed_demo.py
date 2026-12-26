"""Safe, idempotent CLI script to seed clearly labelled `local_sample` demo data.

Usage (from backend/):
    .\\.venv\\Scripts\\python.exe seed_demo.py

Guarantees:
- Never deletes or overwrites existing records.
- Skips duplicate AWBs safely (safe to run multiple times).
- Tags every inserted customer, shipment, NDR event, action, and timeline row
  with `data_source="local_sample"`.
"""

import asyncio
import json

from config import settings
from database import close_db, get_session_factory
from services.repository import seed_sample_records


async def main() -> None:
    if not settings.is_database_configured():
        raise SystemExit("DATABASE_URL is not configured in backend/.env.")

    factory = get_session_factory()
    if factory is None:
        raise SystemExit("Could not initialize database session factory.")

    try:
        async with factory() as session:
            summary = await seed_sample_records(session)
        print("DEMO_SEED_RESULT:", json.dumps(summary, indent=2))
    finally:
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
