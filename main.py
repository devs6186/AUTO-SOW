"""Run the Auto-SOW API server."""
import uvicorn
from config import settings
from app.logging_config import setup_logging, get_logger

if __name__ == "__main__":
    setup_logging(settings.log_level)
    logger = get_logger("main")
    logger.info("Starting Auto-SOW Phase-2 API server...")

    uvicorn.run(
        "app.api:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=True,
        log_level=settings.log_level.lower(),
    )
