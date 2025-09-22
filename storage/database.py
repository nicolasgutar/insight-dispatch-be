import os
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv

load_dotenv()

def get_db_connection():
    """Establishes and returns a PostgreSQL database connection."""
    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise ValueError("DATABASE_URL environment variable is not set")

    try:
        connection = psycopg2.connect(
            database_url,
            cursor_factory=RealDictCursor
        )
        return connection
    except psycopg2.Error as e:
        raise Exception(f"Error connecting to database: {str(e)}")
