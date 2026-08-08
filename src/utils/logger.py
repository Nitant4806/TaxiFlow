import logging
from pathlib import Path

from src.config.settings import settings

# Resolve log level (DEBUG/INFO/WARNING/ERROR) and file path from settings
LOG_LEVEL = getattr(logging, str(settings.LOG_LEVEL).upper(), logging.INFO)
LOG_FILE = settings.LOG_FILE

# Ensure the log directory exists
Path(LOG_FILE).parent.mkdir(parents=True, exist_ok=True)

# Create logger
logger = logging.getLogger("TaxiFlow")
logger.setLevel(LOG_LEVEL)

# Prevent duplicate logs
logger.propagate = False

# Formatter
formatter = logging.Formatter(
    "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)

# Prevent duplicate handlers
if not logger.handlers:
    console_handler = logging.StreamHandler()
    console_handler.setLevel(LOG_LEVEL)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    file_handler.setLevel(LOG_LEVEL)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)