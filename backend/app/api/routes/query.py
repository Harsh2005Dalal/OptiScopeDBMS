from fastapi import APIRouter, HTTPException
from ...models.schemas import QueryRequest, BaselinePlanResponse
from ...services.query_executor import QueryExecutor
from ...services.query_validator import QueryValidationError

router = APIRouter(prefix="/query", tags=["query"])

@router.post("/execute", response_model=BaselinePlanResponse)
def execute_query(req: QueryRequest):
    try:
        response = QueryExecutor.execute_and_analyze(
            sql=req.query,
            timeout_ms=req.timeout_ms,
            analyze=req.analyze,
            buffers=req.buffers,
            fetch_results=True
        )
        return response
    except QueryValidationError as qve:
        raise HTTPException(status_code=400, detail=f"Query validation failed: {str(qve)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Query execution error: {str(e)}")
