from fastapi import APIRouter, HTTPException
from typing import Dict, Any, List
from ...database.connection import test_db_connection
from ...database.schema import get_database_tables, get_table_details

router = APIRouter(prefix="/database", tags=["database"])

@router.get("/status")
def get_db_status() -> Dict[str, Any]:
    return test_db_connection()

@router.get("/tables")
def list_tables() -> List[Dict[str, Any]]:
    try:
        return get_database_tables()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/tables/{table_name}")
def get_table_schema(table_name: str) -> Dict[str, Any]:
    try:
        return get_table_details(table_name)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
