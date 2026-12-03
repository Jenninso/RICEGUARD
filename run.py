from uvicorn import run

from backend.config import get_settings

if __name__ == "__main__":
    settings = get_settings()
    run("backend.main:app", host=settings.host, port=settings.port, reload=True)
