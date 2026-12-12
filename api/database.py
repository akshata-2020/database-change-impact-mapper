
from analyzer.postgres_store import get_connection


def get_db_connection():
    """
    FastAPI dependency that provides a PostgreSQL connection.

    The connection is closed after the request finishes.
    """

    connection = get_connection()

    try:
        yield connection
    finally:
        connection.close()
