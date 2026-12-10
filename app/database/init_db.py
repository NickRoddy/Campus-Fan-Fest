from pathlib import Path
from app.database.db import get_connection


def initialize_database():
    # Locate schema.sql in the same directory as this file
    schema_path = Path(__file__).parent / "schema.sql"

    # Read the SQL commands
    with open(schema_path, "r", encoding="utf-8") as file:
        schema = file.read()

    # Connect to PostgreSQL and execute the schema
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(schema)

    print("Database tables created successfully!")


if __name__ == "__main__":
    initialize_database()