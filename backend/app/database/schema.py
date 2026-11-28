from typing import List, Dict, Any
from .connection import get_db_connection

def get_database_tables() -> List[Dict[str, Any]]:
    """
    Retrieves all user tables with row counts, total size, and index counts.
    """
    query = """
    SELECT 
        c.relname AS table_name,
        n.nspname AS schema_name,
        c.reltuples::bigint AS estimated_row_count,
        pg_total_relation_size(c.oid) AS total_bytes,
        pg_size_pretty(pg_total_relation_size(c.oid)) AS pretty_size,
        (SELECT count(*) FROM pg_index i WHERE i.indrelid = c.oid) AS index_count
    FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE c.relkind = 'r'
      AND n.nspname = 'public'
    ORDER BY c.reltuples DESC;
    """
    with get_db_connection(read_only=True) as conn:
        with conn.cursor() as cur:
            cur.execute(query)
            cols = [desc[0] for desc in cur.description]
            rows = cur.fetchall()
            return [dict(zip(cols, row)) for row in rows]

def get_table_details(table_name: str) -> Dict[str, Any]:
    """
    Retrieves column details and index structures for a specific table.
    """
    columns_query = """
    SELECT 
        column_name,
        data_type,
        character_maximum_length,
        is_nullable,
        column_default
    FROM information_schema.columns
    WHERE table_schema = 'public' AND table_name = %s
    ORDER BY ordinal_position;
    """
    indexes_query = """
    SELECT
        i.relname AS index_name,
        a.attname AS column_name,
        ix.indisunique AS is_unique,
        ix.indisprimary AS is_primary,
        am.amname AS access_method
    FROM pg_class t
    JOIN pg_index ix ON t.oid = ix.indrelid
    JOIN pg_class i ON i.oid = ix.indexrelid
    JOIN pg_am am ON am.oid = i.relam
    JOIN pg_namespace n ON n.oid = t.relnamespace
    JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = ANY(ix.indkey)
    WHERE t.relkind = 'r' 
      AND n.nspname = 'public'
      AND t.relname = %s
    ORDER BY i.relname;
    """
    with get_db_connection(read_only=True) as conn:
        with conn.cursor() as cur:
            cur.execute(columns_query, (table_name,))
            cols = [desc[0] for desc in cur.description]
            columns = [dict(zip(cols, r)) for r in cur.fetchall()]

            cur.execute(indexes_query, (table_name,))
            idx_cols = [desc[0] for desc in cur.description]
            indexes = [dict(zip(idx_cols, r)) for r in cur.fetchall()]

            return {
                "table_name": table_name,
                "columns": columns,
                "indexes": indexes
            }
