"""NeuroTact FastAPI — main application entry point."""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from .config import get_settings
from .db.postgres import init_db, close_db
from .db.redis import close_redis

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("neurotact")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    settings = get_settings()
    logger.info(f"🚀 NeuroTact starting — {settings.app_name}")

    # Initialize database tables
    try:
        await init_db()
        logger.info("✅ PostgreSQL connected, tables created")
    except Exception as e:
        logger.warning(f"⚠️  PostgreSQL not available: {e}")
        logger.warning("   Run: docker-compose up -d")

    # Check Redis
    try:
        from .db.redis import get_redis
        r = get_redis()
        r.ping()
        logger.info("✅ Redis connected")
    except Exception as e:
        logger.warning(f"⚠️  Redis not available: {e}")

    # Check LLM
    try:
        from .coaching.llm import get_llm
        llm = get_llm()
        if llm.is_available():
            logger.info(f"✅ LLM available: {llm.get_model_name()}")
        else:
            logger.warning(f"⚠️  LLM not available ({llm.get_model_name()})")
            logger.warning("   Run: ollama serve && ollama pull mistral")
    except Exception:
        logger.warning("⚠️  LLM check failed")

    # Create upload directories
    Path(settings.demo_upload_dir).mkdir(parents=True, exist_ok=True)

    yield

    # Shutdown
    logger.info("Shutting down NeuroTact...")
    await close_db()
    await close_redis()


# Create app
app = FastAPI(
    title="NeuroTact",
    description="CS2 AI Coaching Platform — Game State Integration, Demo Analysis, Live Coaching",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS — allow frontend dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",      # Vite dev server
        "http://localhost:3000",      # Alternative
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files for minimap images
maps_dir = Path(__file__).parent.parent / "frontend" / "public" / "maps"
if maps_dir.exists():
    app.mount("/maps", StaticFiles(directory=str(maps_dir)), name="maps")

# ── Register routers ────────────────────────────────────────────────

# GSI listener
from .gsi.listener import router as gsi_router
app.include_router(gsi_router)

# API routes
from .api.routes.matches import router as matches_router
from .api.routes.players import router as players_router
from .api.routes.heatmaps import router as heatmaps_router
from .api.routes.coaching import router as coaching_router
from .api.routes.analysis import router as analysis_router
app.include_router(matches_router)
app.include_router(players_router)
app.include_router(heatmaps_router)
app.include_router(coaching_router)
app.include_router(analysis_router)

# WebSocket
from .api.websocket import router as ws_router
app.include_router(ws_router)


# ── Root endpoint ────────────────────────────────────────────────────

@app.get("/")
async def root():
    return {
        "app": "NeuroTact",
        "version": "0.1.0",
        "description": "CS2 AI Coaching Platform",
        "endpoints": {
            "gsi": "/gsi (POST — CS2 Game State Integration)",
            "gsi_status": "/gsi/status (GET — check GSI connection)",
            "matches": "/api/matches (GET — list matches)",
            "players": "/api/players/search?q= (GET — search players)",
            "heatmaps": "/api/heatmaps/{match_id} (GET — generate heatmap)",
            "coaching": "/api/coaching/{match_id}/analyze (POST — LLM analysis)",
            "ws_coaching": "/ws/coaching (WebSocket — live coaching alerts)",
            "ws_gsi": "/ws/gsi (WebSocket — live GSI state)",
        }
    }


@app.get("/health")
async def health():
    """Health check endpoint."""
    gsi_connected = False
    try:
        from .db.redis import get_latest_gsi
        gsi_state = await get_latest_gsi()
        gsi_connected = gsi_state is not None
    except Exception:
        pass  # Redis may not be running

    return {
        "status": "ok",
        "gsi_connected": gsi_connected,
    }
