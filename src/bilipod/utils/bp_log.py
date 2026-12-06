# Logger class definition
import sys

from loguru import logger


class Logger:
    @staticmethod
    def setup(config):
        logger.remove()  # Clear existing handlers

        # Setup file handler if filename is provided in the config
        if hasattr(config, "filename") and config.filename:
            # max_size is expressed in MB and max_age in days: loguru needs the
            # unit as a string, otherwise a bare int means bytes / file count
            # and the log gets rotated on every record.
            max_size = getattr(config, "max_size", None) or 50
            max_age = getattr(config, "max_age", None) or 30
            logger.add(
                config.filename,
                rotation=f"{max_size} MB",
                retention=f"{max_age} days",
                level="DEBUG" if hasattr(config, "debug") and config.debug else "INFO",
                format="[{time:YYYY-MM-DD HH:mm:ss} {level:<8} | {file}:{module}.{function}:{line}]  {message}",
                compression=(
                    "zip" if hasattr(config, "compress") and config.compress else None
                ),
                mode="a",
            )
            logger.add(
                sys.stdout,
                level="DEBUG" if hasattr(config, "debug") and config.debug else "INFO",
            )

    @staticmethod
    def get_logger():
        return logger
