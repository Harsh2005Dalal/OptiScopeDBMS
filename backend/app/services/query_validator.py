import sqlparse
from sqlparse.sql import Statement
from typing import Tuple

class QueryValidationError(Exception):
    pass

FORBIDDEN_KEYWORDS = {
    "INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "TRUNCATE", 
    "CREATE", "GRANT", "REVOKE", "COPY", "EXECUTE", "CALL",
    "VACUUM", "REINDEX", "CLUSTER", "LOCK", "COMMENT", "SECURITY",
    "RENAME", "REFRESH", "DISCARD"
}

ALLOWED_START_KEYWORDS = {
    "SELECT", "WITH", "EXPLAIN"
}

def validate_read_only_query(sql: str) -> Tuple[bool, str]:
    """
    Validates that the provided SQL query is strictly a read-only query.
    Rejects data-modifying statements (DML), data-definition statements (DDL),
    administrative commands, and multiple statement payloads.
    
    Returns (is_valid, sanitized_sql) or raises QueryValidationError.
    """
    if not sql or not sql.strip():
        raise QueryValidationError("Query cannot be empty.")

    cleaned_sql = sql.strip()
    
    # Parse SQL statements
    parsed_statements = sqlparse.parse(cleaned_sql)
    if not parsed_statements:
        raise QueryValidationError("Unable to parse SQL query.")

    # Disallow multiple semicolon-separated statements to prevent stacked statement attacks
    non_empty_statements = [s for s in parsed_statements if str(s).strip().rstrip(";")]
    if len(non_empty_statements) > 1:
        raise QueryValidationError("Multiple SQL statements in a single execution are prohibited.")

    statement: Statement = non_empty_statements[0]
    
    # Extract first significant token
    first_token = statement.token_first(skip_ws=True, skip_cm=True)
    if not first_token:
        raise QueryValidationError("Empty statement after removing comments.")

    first_keyword = first_token.value.upper()
    if first_keyword not in ALLOWED_START_KEYWORDS:
        raise QueryValidationError(
            f"Prohibited query type: Statement begins with '{first_keyword}'. "
            "Only read-only SELECT or CTE (WITH ... SELECT) queries are permitted."
        )

    # Deep scan of all tokens for forbidden DDL / DML keywords
    for token in statement.flatten():
        val = token.value.upper()
        if val in FORBIDDEN_KEYWORDS:
            raise QueryValidationError(
                f"Prohibited keyword detected: '{val}'. Data modification or schema alteration is strictly forbidden."
            )

    # Ensure if WITH is used, it does not contain INSERT / UPDATE / DELETE (data-modifying CTEs in PostgreSQL)
    if first_keyword == "WITH":
        has_modifying_cte = False
        for token in statement.flatten():
            if token.value.upper() in {"INSERT", "UPDATE", "DELETE"}:
                has_modifying_cte = True
                break
        if has_modifying_cte:
            raise QueryValidationError("Data-modifying CTEs (WITH ... INSERT/UPDATE/DELETE) are prohibited.")

    return True, cleaned_sql
