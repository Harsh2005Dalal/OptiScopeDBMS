from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .api.routes import database, query, optimizer, workload
from .database.connection import test_db_connection

app = FastAPI(
    title="SQL Query Optimizer and Visualizer",
    description="Evidence-based PostgreSQL query analysis, Q-error diagnostic engine, and plan optimizer.",
    version="1.0.0"
)

# Enable CORS for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API routers
app.include_router(database.router, prefix="/api")
app.include_router(query.router, prefix="/api")
app.include_router(optimizer.router, prefix="/api")
app.include_router(workload.router, prefix="/api")

@app.get("/api/health")
def health_check():
    db_status = test_db_connection()
    return {
        "status": "online",
        "database_connected": db_status["connected"],
        "database_name": db_status["database"],
        "postgres_version": db_status["version"]
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
