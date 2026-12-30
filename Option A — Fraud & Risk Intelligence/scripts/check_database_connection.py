
from sqlalchemy import text

from app.core.config import settings
from app.database.connection import engine, SessionLocal
from app.database.base import Base


def main():
    """Check database configuration, connection, session, and ORM Base."""

    print("=" * 60)
    print("RISKLENS DATABASE CONNECTION CHECK")
    print("=" * 60)

    # 1. Check database configuration.
    print("\n[1] DATABASE CONFIGURATION")
    print(f"Database URL: {settings.DATABASE_URL}")

    # 2. Check SQLAlchemy engine.
    print("\n[2] SQLALCHEMY ENGINE")
    print(f"Engine created: {engine is not None}")

    # 3. Test database connection.
    print("\n[3] DATABASE CONNECTION")

    try:
        with engine.connect() as connection:
            result = connection.execute(
                text("SELECT 1")
            ).scalar()

            print(f"Connection successful: {result == 1}")

    except Exception as error:
        print(f"Connection failed: {error}")
        raise

    # 4. Test database session.
    print("\n[4] DATABASE SESSION")

    db = SessionLocal()

    try:
        result = db.execute(
            text("SELECT 1")
        ).scalar()

        print(f"Session successful: {result == 1}")

    finally:
        db.close()

    # 5. Check ORM Base.
    print("\n[5] ORM BASE")
    print(f"Base available: {Base is not None}")

    print("\n" + "=" * 60)
    print("DATABASE CONNECTION CHECK COMPLETED")
    print("=" * 60)


if __name__ == "__main__":
    main()
