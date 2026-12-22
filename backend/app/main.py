from fastapi import FastAPI
from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from app.database import engine





app = FastAPI(
    title="OpsPilot",
    description="AI-assisted application reliability platform",
    version="0.1.0"
)


@app.get("/")
def root():
    return {"message": "Welcome to OpsPilot"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}

#database readiness check endpoint
@app.get("/ready")
def readiness_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {"status": "ready"}

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        )