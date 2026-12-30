
from dotenv import load_dotenv

from app.db.database import (
    check_database_connection,
    get_database_path,
    get_table_names,
    initialize_database,
)


def main() -> None:
    """Initialize the OpsFlow AI database."""
    load_dotenv()

    print("Initializing OpsFlow AI database...")

    initialize_database()

    if not check_database_connection():
        raise RuntimeError("Database connection verification failed.")

    print(f"Database location: {get_database_path()}")
    print("Database tables:")

    for table_name in get_table_names():
        print(f"- {table_name}")

    print("Database initialization completed successfully.")


if __name__ == "__main__":
    main()
