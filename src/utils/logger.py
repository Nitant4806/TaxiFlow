import logging
from pathlib import Path

# Create logs directory
Path("logs").mkdir(exist_ok=True)

# Create logger
logger = logging.getLogger("TaxiFlow")
logger.setLevel(logging.INFO)

# Prevent duplicate logs
logger.propagate = False

# Formatter
formatter = logging.Formatter(
    "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)

# Console Handler
console_handler = logging.StreamHandler()
console_handler.setFormatter(formatter)

# File Handler
file_handler = logging.FileHandler(
    "logs/taxiflow.log",
    encoding="utf-8"
)
file_handler.setFormatter(formatter)

# Prevent duplicate handlers
if not logger.handlers:
    logger.addHandler(console_handler)
    logger.addHandler(file_handler)