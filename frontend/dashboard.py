"""Launch with python -m uvicorn frontend.dashboard:app --host 127.0.0.1 --port 8000."""
from pathlib import Path

from fastapi.responses import FileResponse
from api.server import app


@app.get("/", include_in_schema=False)
def dashboard_page():
    """Serve only the dashboard file. Business endpoints still require the API key."""
    return FileResponse(
        Path(__file__).with_name("saathi.html"),
        headers={
            "Content-Security-Policy": "default-src 'none'; script-src 'unsafe-inline'; "
            "style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; "
            "form-action 'none'; base-uri 'none'",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
        },
    )
