import psycopg
from contextlib import contextmanager
from typing import Generator, Dict, Any, Optional
from ..config import settings

class DatabaseConnectionError(Exception):
    pass

@contextmanager
def get_db_connection(
    timeout_ms: Optional[int] = None,
    read_only: bool = True,
    planner_settings: Optional[Dict[str, str]] = None
) -> Generator[psycopg.Connection, None, None]:
    """
    Provides a managed PostgreSQL connection with configured timeout,
    read-only transaction isolation, and optional transaction-local planner settings.
    """
    effective_timeout = timeout_ms if timeout_ms is not None else settings.QUERY_TIMEOUT_MS
    try:
        conn = psycopg.connect(
            settings.connection_uri,
            autocommit=False
        )
    except Exception as e:
        raise DatabaseConnectionError(f"Failed to connect to PostgreSQL at {settings.POSTGRES_HOST}:{settings.POSTGRES_PORT}: {str(e)}")

    try:
        with conn.cursor() as cur:
            # Set statement timeout to prevent runaway queries
            cur.execute(f"SET statement_timeout = {int(effective_timeout)};")
            
            # Apply transaction-local planner settings if supplied
            if planner_settings:
                for param, val in planner_settings.items():
                    # Sanitize planner parameter names (alphanumeric + underscores)
                    clean_param = "".join(c for c in param if c.isalnum() or c == "_")
                    clean_val = "".join(c for c in str(val) if c.isalnum() or c in ("_", "-", "."))
                    cur.execute(f"SET LOCAL {clean_param} = '{clean_val}';")

            if read_only and settings.READ_ONLY_ENFORCEMENT:
                cur.execute("SET TRANSACTION READ ONLY;")

        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def test_db_connection() -> Dict[str, Any]:
    """Test connection and retrieve database metadata."""
    try:
        with psycopg.connect(settings.connection_uri, autocommit=True) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT version(), current_database(), current_user, inet_server_port();")
                row = cur.fetchone()
                return {
                    "connected": True,
                    "version": row[0] if row else "Unknown",
                    "database": row[1] if row else settings.POSTGRES_DB,
                    "user": row[2] if row else settings.POSTGRES_USER,
                    "port": row[3] if row else settings.POSTGRES_PORT,
                    "host": settings.POSTGRES_HOST,
                    "error": None
                }
    except Exception as e:
        return {
            "connected": False,
            "version": None,
            "database": settings.POSTGRES_DB,
            "user": settings.POSTGRES_USER,
            "port": settings.POSTGRES_PORT,
            "host": settings.POSTGRES_HOST,
            "error": str(e)
        }
