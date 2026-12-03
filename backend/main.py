from contextlib import asynccontextmanager
from html import escape
from pathlib import Path
import re

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from backend.config import get_settings
from backend.database import Base, SessionLocal, engine
from backend.models import SystemLog  # noqa: F401
from backend.routers import auth, catalog, detection, devices, install, reports
from backend.routers.auth import ensure_user_avatar_column
from backend.services.seed import initialize_data

settings = get_settings()
limiter = Limiter(key_func=get_remote_address)


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    try:
        ensure_user_avatar_column(engine)
    except Exception:
        pass
    db = SessionLocal()
    try:
        initialize_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="RiceGuard AI API",
    description="ML-based rice disease and insect damage identification with treatment/management recommendations.",
    version="1.0.0",
    docs_url="/api/docs" if settings.app_env != "production" else None,
    redoc_url="/api/redoc" if settings.app_env != "production" else None,
    lifespan=lifespan,
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list or ["*"],
    # PC itself plus private LAN addresses, so a phone on the same Wi-Fi can reach the API.
    allow_origin_regex=(
        r"https?://(localhost|127\.0\.0\.1|10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
        r"|192\.168\.\d{1,3}\.\d{1,3}|172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})(:\d+)?"
    ),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(detection.router)
app.include_router(catalog.router)
app.include_router(devices.router)
app.include_router(reports.router)
app.include_router(install.router)

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
UPLOADS = Path(settings.upload_dir)
UPLOADS.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(UPLOADS)), name="uploads")
app.mount("/css", StaticFiles(directory=str(FRONTEND / "css")), name="css")
app.mount("/js", StaticFiles(directory=str(FRONTEND / "js")), name="js")
app.mount("/assets", StaticFiles(directory=str(FRONTEND / "assets")), name="assets")


def _apply_include_php(text: str, nav_page: str) -> str:
    replacements = {
        "<?= date('Y') ?>": "2026",
        "<?= $navPage === 'home' ? 'active' : '' ?>": "active" if nav_page == "home" else "",
        "<?= $navPage === 'terms' ? 'active' : '' ?>": "active" if nav_page == "terms" else "",
        "<?= $navPage === 'login' ? 'active' : '' ?>": "active" if nav_page == "login" else "",
        "<?= $navPage === 'register' ? 'active' : '' ?>": "active" if nav_page == "register" else "",
        "<?= $navPage === 'install' ? 'active' : '' ?>": "active" if nav_page == "install" else "",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return re.sub(r"<\?(?:php|=).*?\?>", "", text, flags=re.DOTALL)


def _expand_includes(html: str, nav_page: str = "") -> str:
    def repl(match: re.Match) -> str:
        include_path = FRONTEND / "includes" / match.group(1)
        if not include_path.exists():
            return ""
        return _apply_include_php(include_path.read_text(encoding="utf-8"), nav_page)

    return re.sub(
        r"<\?php\s+require(?:_once)?\s+__DIR__\s*\.\s*['\"]/includes/([^'\"]+)['\"]\s*;\s*\?>",
        repl,
        html,
        flags=re.IGNORECASE,
    )


PWA_BOOT = """
  <script>
    if ("serviceWorker" in navigator) {
      window.addEventListener("load", () => navigator.serviceWorker.register("sw.js").catch(() => {}));
    }
  </script>
"""

THEME_BOOT = """
  <script>
    (function () {
      try {
        var mode = localStorage.getItem("riceguard_color_mode") || "system";
        var bg = localStorage.getItem("riceguard_bg_theme") || "field";
        var custom = localStorage.getItem("riceguard_bg_color") || "#eef6ef";
        var dark = mode === "dark" || (mode === "system" && window.matchMedia("(prefers-color-scheme: dark)").matches);
        var theme = dark ? "dark" : "light";
        var root = document.documentElement;
        root.setAttribute("data-color-mode", mode);
        root.setAttribute("data-theme", theme);
        root.setAttribute("data-bg", bg);
        root.style.colorScheme = theme;
        if (bg === "custom") root.style.setProperty("--custom-bg", custom);
      } catch (e) {}
    })();
  </script>
"""


def render_php_page(page_name: str) -> HTMLResponse:
    path = FRONTEND / f"{page_name}.php"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Page not found.")
    source = path.read_text(encoding="utf-8")
    title_match = re.search(r"\$pageTitle = '([^']*)'", source)
    extra_match = re.search(r"\$extraHead = '(.*)';", source)
    nav_match = re.search(r"\$navPage = '([^']*)'", source)
    title = title_match.group(1) if title_match else "RiceGuard AI"
    extra = extra_match.group(1) if extra_match else ""
    nav_page = nav_match.group(1) if nav_match else ""
    body = _expand_includes(source.split("?>", 1)[-1], nav_page)
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{escape(title)}</title>
  <link rel="icon" type="image/png" href="assets/favicon.png" />
  {THEME_BOOT}
  <link rel="stylesheet" href="css/app.css" />
  <link rel="manifest" href="manifest.json" />
  <meta name="theme-color" content="#2e7d32" />
  <meta name="mobile-web-app-capable" content="yes" />
  <meta name="apple-mobile-web-app-capable" content="yes" />
  <link rel="apple-touch-icon" href="assets/icon-192.png" />
  {extra}
  <script>window.RICEGUARD_API = "";</script>
  {PWA_BOOT}
  <script src="js/theme.js"></script>
</head>
{body}
"""
    return HTMLResponse(html)


@app.get("/manifest.json")
def manifest():
    return FileResponse(FRONTEND / "manifest.json", media_type="application/manifest+json")


@app.get("/sw.js")
def service_worker():
    return FileResponse(
        FRONTEND / "sw.js",
        media_type="application/javascript",
        headers={"Cache-Control": "no-cache"},
    )


@app.get("/api/health")
def health():
    return {"status": "ok", "app": settings.app_name}


@app.get("/")
def root():
    return render_php_page("index")


@app.get("/{page_name}.php")
def php_page(page_name: str):
    return render_php_page(page_name)
