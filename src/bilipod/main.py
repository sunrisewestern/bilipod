import argparse
import asyncio
import shutil
import signal
import threading
import time
from pathlib import Path

from bilibili_api import request_settings
from tinydb import TinyDB

from .bp_class import Pod
from .executing import (
    data_initialize,
    run_web_server,
    schedule_job,
    schedule_pod_update,
    update_episodes,
    watch_feed_config_changes,
)
from .executing.scheduler import bind_service_event_loop, run_pending
from .utils.bp_log import Logger
from .utils.config_parser import BiliPodConfig
from .utils.login import get_credential, update_credential

BANNER = r"""
.______    __   __       __  .______     ______    _______
|   _  \  |  | |  |     |  | |   _  \   /  __  \  |       \
|  |_)  | |  | |  |     |  | |  |_)  | |  |  |  | |  .--.  |
|   _  <  |  | |  |     |  | |   ___/  |  |  |  | |  |  |  |
|  |_)  | |  | |  `----.|  | |  |      |  `--'  | |  '--'  |
|______/  |__| |_______||__| | _|       \______/  |_______/
"""

stop_event = threading.Event()  # Event to signal program termination


def signal_handler(signum, frame):
    global stop_event
    logger = Logger().get_logger()
    logger.info(f"Received signal {signum}. Stopping...")
    stop_event.set()


def run_scheduler():
    while True:
        run_pending()
        time.sleep(1)


async def run_service(config: BiliPodConfig, db_path: str, config_path: str):

    request_settings.set("impersonate", "chrome131")
    bind_service_event_loop()

    logger = Logger().get_logger()

    data_dir = Path(config.storage.data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)

    web_server_thread = threading.Thread(
        target=run_web_server,
        args=(
            config.server,
            data_dir,
        ),
        daemon=True,
    )
    web_server_thread.start()

    # load and check credential
    credential = await get_credential(config=config)

    logger.info(BANNER)
    logger.info("Start initializing...")

    # init db
    db_path = Path(db_path)
    if db_path.exists():
        # backup old db
        shutil.copyfile(db_path, db_path.with_suffix(".bak"))
        db_path.unlink()
    else:
        db_path.parent.mkdir(parents=True, exist_ok=True)

    db = TinyDB(db_path)
    pod_tbl = db.table("pod")
    episode_tbl = db.table("episode")

    # media dir init
    media_dir = data_dir / "media"
    if not media_dir.exists():
        media_dir.mkdir(parents=True, exist_ok=True)

    # initialize pod and episodes
    try:
        await data_initialize(
            config=config,
            pod_tbl=pod_tbl,
            episode_tbl=episode_tbl,
            credential=credential,
        )
        logger.info("Finished initializing...")
    except Exception as e:
        # Keep serving the already downloaded media/RSS when the upstream API
        # is unreachable (e.g. DNS not ready yet in the container). The
        # scheduler retries the update later.
        logger.error(
            f"Initialization failed ({type(e).__name__}: {e}). "
            "Starting with cached data; scheduled updates will retry."
        )

    # create task to update episodes when pod is updated
    asyncio.create_task(update_episodes(pod_tbl, episode_tbl, credential))

    # update pod by scheduler
    logger.info("Starting scheduler...")
    for pod_info in pod_tbl.all():
        pod = Pod.from_dict(pod_info)
        schedule_pod_update(pod=pod, pod_tbl=pod_tbl, credential=credential)

    # update token every 6 hours
    schedule_job(
        update_interval="6h",
        job=update_credential,
        credential=credential,
        cookie_file_path=config.token.cookie_file_path if config.token else None,
    )

    asyncio.create_task(
        watch_feed_config_changes(
            config_path=config_path,
            server_config=config.server,
            data_dir=data_dir,
            pod_tbl=pod_tbl,
            episode_tbl=episode_tbl,
            credential=credential,
            initial_feeds=config.feeds,
        )
    )

    run_scheduler_thread = threading.Thread(target=run_scheduler, daemon=True)
    run_scheduler_thread.start()

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    try:
        while not stop_event.is_set():
            await asyncio.sleep(1)
    except (KeyboardInterrupt, SystemExit):
        logger.info("Received KeyboardInterrupt. Stopping...")
        stop_event.set()


def main():
    parser = argparse.ArgumentParser(
        description="Long-running service to process data."
    )
    parser.add_argument(
        "--config", type=str, required=True, help="Path to the configuration file."
    )
    parser.add_argument(
        "--db", type=str, required=True, help="Path to the database file."
    )
    args = parser.parse_args()

    try:
        config = BiliPodConfig.from_yaml(args.config)
        print("Configuration loaded successfully.")
    except Exception as e:
        print(f"An error occurred while loading the configuration: {e}")
        exit(1)

    # init logger
    Logger.setup(config=config.log)

    asyncio.run(run_service(config, args.db, args.config))
