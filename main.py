import logging

from config.settings import settings

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)


if __name__ == '__main__':
    logger.info("Starting %s v%s", settings.APP_NAME, settings.APP_VERSION)
    from bot.main import Bot
    bot = Bot()
    bot.run()