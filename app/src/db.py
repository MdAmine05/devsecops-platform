import os
import psycopg2
from dotenv import load_dotenv

# Load variables from .env into the process environment
load_dotenv()

def get_connection():
    """
    Opens and returns a new connection to PostgreSQL.
    Credentials come from environment variables, never hardcoded.
    """
    conn = psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "scandb"),
        user=os.getenv("DB_USER", "scanuser"),
        password=os.getenv("DB_PASSWORD", "changeme"),
        connect_timeout=5,  # fail fast instead of hanging for minutes
    )
    return conn
