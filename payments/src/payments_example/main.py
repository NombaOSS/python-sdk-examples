import sys

import uvicorn

from payments_example.app import app, list_routes
from payments_example.config import settings
from payments_example.database import init_db
from payments_example.logger import get_logger

logger = get_logger("Bootstrap")


def main() -> None:
    try:
        init_db()
        logger.info(f"Server is running on port {settings.port}")
        logger.info("Available routes:")
        for route in list_routes():
            logger.info(f"  {route}")
        uvicorn.run(app, host="0.0.0.0", port=settings.port, log_level="warning")
    except Exception as error:
        logger.error(str(error), exc_info=error)
        sys.exit(1)


if __name__ == "__main__":
    main()
