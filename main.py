import logging
import os

from config.settings import settings

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=os.environ.get("LOG_LEVEL", "INFO").upper(),
)
for _noisy in ("httpx", "httpcore", "telegram", "apscheduler"):
    logging.getLogger(_noisy).setLevel(logging.WARNING)
    
logger = logging.getLogger(__name__)


if __name__ == '__main__':
    logger.info("Starting %s v%s", settings.APP_NAME, settings.APP_VERSION)
    from bot.main import Bot
    bot = Bot()
    bot.run()