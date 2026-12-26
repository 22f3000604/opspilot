from app.ui import mount_dashboard
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from app.database import engine

from app.api.routes import admin, applications, auth, monitors


app = FastAPI(
    title="OpsPilot",
    description="AI-assisted application reliability platform",
    version="0.1.0"
)

app.include_router(auth.router, prefix="/api/v1")
app.include_router(admin.router, prefix="/api/v1")
app.include_router(applications.router, prefix="/api/v1")
app.include_router(monitors.router, prefix="/api/v1")


@app.get("/")
def root(request: Request):
    if "text/html" in request.headers.get("accept", "") and dashboard_enabled:
        return RedirectResponse("/login")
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


dashboard_enabled = mount_dashboard(app)
