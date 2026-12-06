import sys
from pathlib import Path
from types import SimpleNamespace

from loguru import logger

from src.bilipod.utils.bp_log import Logger


def test_file_sink_uses_mb_and_days_units(tmp_path):
    """max_size is in MB and max_age in days, not bytes/records."""
    log_file = tmp_path / "bilipod.log"
    config = SimpleNamespace(
        filename=str(log_file),
        max_size=50,
        max_age=30,
        compress=True,
        debug=False,
    )

    Logger.setup(config=config)
    try:
        for i in range(500):
            logger.info(f"line {i} " + "x" * 80)

        # 50 MB rotation must not fire for ~40 KB of logs, and the loguru
        # handler must keep a single file instead of rotating every record.
        rotated = sorted(Path(tmp_path).glob("bilipod*.zip"))
        assert rotated == []
        assert log_file.stat().st_size > 10_000
    finally:
        logger.remove()
        logger.add(sys.stdout, level="INFO")
