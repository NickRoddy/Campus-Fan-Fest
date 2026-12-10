
import os
import psycopg
from dotenv import load_dotenv

# Load environment variables from the project root
load_dotenv()

# PostgreSQL connection settings
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5434")
DB_NAME = os.getenv("POSTGRES_DB", "campus_fanfest")
DB_USER = os.getenv("POSTGRES_USER", "campus_admin")
DB_PASSWORD = os.getenv("POSTGRES_PASSWORD")


def get_connection():
    """Create and return a PostgreSQL database connection."""
    return psycopg.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD
    )
