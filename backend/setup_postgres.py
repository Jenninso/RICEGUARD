"""Create RiceGuard tables and seed data in PostgreSQL."""
from backend.database import Base, SessionLocal, engine
from backend.models import *  # noqa: F401
from backend.services.seed import initialize_data


def main() -> None:
    print("Connecting to", engine.url)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        initialize_data(db)
        print("Tables created and seed data loaded into riceguard_db.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
