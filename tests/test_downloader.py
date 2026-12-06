import asyncio

from loguru import logger

from src.bilipod.bp_class import Episode
from src.bilipod.downloader import downloader


def test_failed_downloads_are_named_in_the_log(monkeypatch):
    episodes = [
        Episode(bvid=bvid, format="audio", quality="low")
        for bvid in ("BV1aaa", "BV1bbb")
    ]

    async def always_fail(episodes, chunk_size, credential):
        return list(episodes)

    monkeypatch.setattr(downloader, "process_chunks", always_fail)

    messages = []
    sink_id = logger.add(lambda message: messages.append(str(message)), level="ERROR")
    try:
        asyncio.run(downloader.download_episodes(episodes, max_attempts=2))
    finally:
        logger.remove(sink_id)

    assert any(
        "2 episodes failed to download after all retries: BV1aaa, BV1bbb" in message
        for message in messages
    )
