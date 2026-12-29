
from app.database.base import Base
from app.database.connection import engine

# Import all models so SQLAlchemy registers their tables
# in Base.metadata before create_all() is executed.
import app.models


def create_tables():
    """Create all database tables that do not exist yet."""
    Base.metadata.create_all(bind=engine)


if __name__ == "__main__":
    create_tables()
    print("Database tables created successfully.")
