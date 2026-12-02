import logging

from recruit_ai.app.db.database import init_db
from recruit_ai.app.logging_config import setup_logging


logger = logging.getLogger(__name__)


if __name__ == "__main__":
    setup_logging()
    init_db()
    logger.info("Database initialized successfully")