
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from api.routes.uploads import router as uploads_router

from api.routes.project import router as projects_router
from api.routes.analyses import router as analyses_router
from api.routes.graph import router as graph_router

from analyzer.postgres_store import get_connection


app = FastAPI(
    title="Database Change Impact Mapper API",
    description=(
        "REST API for analyzing database schema changes "
        "and their impact on application code."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5174",
],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {
        "message": "Database Change Impact Mapper API is running",
        "status": "healthy",
    }


@app.get("/health")
def health():

    connection = None

    try:
        connection = get_connection()

        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()

        return {
            "status": "healthy",
            "database": "connected",
            "service": "Database Change Impact Mapper API"
        }

    except Exception:
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "database": "disconnected"
            }
        )

    finally:
        if connection is not None:
            connection.close()


app.include_router(projects_router)
app.include_router(analyses_router)
app.include_router(graph_router)
app.include_router(uploads_router)