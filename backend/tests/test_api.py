import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health_check_endpoint():
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "online"
    assert data["database_connected"] is True

def test_database_tables_endpoint():
    response = client.get("/api/database/tables")
    assert response.status_code == 200
    tables = response.json()
    assert isinstance(tables, list)
    table_names = [t["table_name"] for t in tables]
    assert "customers" in table_names
    assert "orders" in table_names

def test_workload_queries_endpoint():
    response = client.get("/api/workload/queries")
    assert response.status_code == 200
    queries = response.json()
    assert len(queries) == 10
    assert queries[0]["id"] == "Q1"

def test_query_execute_valid():
    payload = {
        "query": "SELECT id, username, segment FROM customers WHERE country = 'USA' LIMIT 5;",
        "analyze": True,
        "buffers": True
    }
    response = client.post("/api/query/execute", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "plan_tree" in data
    assert "execution_time_ms" in data
    assert "q_error_summary" in data
    assert len(data["sample_rows"]) <= 5

def test_query_execute_invalid_dml():
    payload = {
        "query": "DELETE FROM customers WHERE id = 1;",
        "analyze": True
    }
    response = client.post("/api/query/execute", json=payload)
    assert response.status_code == 400
    assert "DELETE" in response.json()["detail"]
