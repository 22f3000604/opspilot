from pathlib import Path
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


def mount_dashboard(app):
    dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if not (dist / "index.html").exists():
        return False
    app.mount("/assets", StaticFiles(directory=dist / "assets"))

    @app.get("/login", include_in_schema=False)
    @app.get("/register", include_in_schema=False)
    @app.get("/dashboard", include_in_schema=False)
    @app.get("/admin", include_in_schema=False)
    def dashboard():
        return FileResponse(dist / "index.html")

    return True
