import pytest
from app.services.query_validator import validate_read_only_query, QueryValidationError

def test_valid_select_queries():
    valid_sqls = [
        "SELECT * FROM customers;",
        "SELECT id, name FROM categories WHERE department = 'Electronics';",
        "WITH top_orders AS (SELECT id, total_amount FROM orders WHERE total_amount > 500) SELECT * FROM top_orders;",
        "SELECT c.name, COUNT(o.id) FROM customers c JOIN orders o ON c.id = o.customer_id GROUP BY c.name HAVING COUNT(o.id) > 2 ORDER BY c.name;"
    ]
    for sql in valid_sqls:
        is_valid, _ = validate_read_only_query(sql)
        assert is_valid is True

def test_reject_dml_queries():
    invalid_sqls = [
        "INSERT INTO customers (username) VALUES ('hacker');",
        "UPDATE customers SET status = 'SUSPENDED' WHERE id = 1;",
        "DELETE FROM orders WHERE id = 10;",
        "TRUNCATE TABLE shipments;"
    ]
    for sql in invalid_sqls:
        with pytest.raises(QueryValidationError):
            validate_read_only_query(sql)

def test_reject_ddl_queries():
    invalid_sqls = [
        "DROP TABLE customers;",
        "ALTER TABLE orders ADD COLUMN test INT;",
        "CREATE TABLE test_table (id INT);",
        "GRANT ALL PRIVILEGES ON customers TO public;"
    ]
    for sql in invalid_sqls:
        with pytest.raises(QueryValidationError):
            validate_read_only_query(sql)

def test_reject_stacked_queries():
    stacked = "SELECT * FROM customers; DROP TABLE orders;"
    with pytest.raises(QueryValidationError) as exc:
        validate_read_only_query(stacked)
    assert "Multiple SQL statements" in str(exc.value)

def test_reject_modifying_cte():
    modifying_cte = "WITH deleted AS (DELETE FROM orders RETURNING *) SELECT * FROM deleted;"
    with pytest.raises(QueryValidationError):
        validate_read_only_query(modifying_cte)
