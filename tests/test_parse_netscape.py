import asyncio

from src.bilipod.utils import parse_netscape
from src.bilipod.utils.config_parser import BiliPodConfig
from src.bilipod.utils.login import persist_credential, update_credential
from src.bilipod.utils.parse_netscape import (
    parse_netscape_cookies,
    update_netscape_cookies,
)

COOKIE_FILE = (
    "# Netscape HTTP Cookie File\n"
    "# This is a generated file! Do not edit.\n"
    "\n"
    ".bilibili.com\tTRUE\t/\tFALSE\t1817151742\tbuvid3\told-buvid3\n"
    "#HttpOnly_.bilibili.com\tTRUE\t/\tTRUE\t1817151742\tSESSDATA\told-sess\n"
    ".bilibili.com\tTRUE\t/\tFALSE\t1817151742\tbili_jct\told-jct\n"
    ".bilibili.com\tTRUE\t/\tFALSE\t1817151742\tDedeUserID\t42\n"
    ".bilibili.com\tTRUE\t/\tFALSE\t1817151742\tsid\tkeep-me\n"
)


class FakeCredential:
    def __init__(self, needs_refresh=True):
        self.sessdata = "old-sess"
        self.bili_jct = "old-jct"
        self.dedeuserid = "42"
        self.ac_time_value = "old-refresh"
        self.needs_refresh = needs_refresh

    async def check_valid(self):
        return True

    async def check_refresh(self):
        return self.needs_refresh

    async def refresh(self):
        self.sessdata = "new-sess"
        self.bili_jct = "new-jct"
        self.ac_time_value = "new-refresh"


def write_cookie_file(tmp_path):
    cookie_file = tmp_path / "cookie.txt"
    cookie_file.write_text(COOKIE_FILE, encoding="utf-8")
    return cookie_file


def test_update_replaces_values_and_keeps_other_cookies(tmp_path):
    cookie_file = write_cookie_file(tmp_path)

    update_netscape_cookies(
        str(cookie_file),
        {
            "SESSDATA": "new-sess",
            "bili_jct": "new-jct",
            "DedeUserID": "42",
            "ac_time_value": "new-refresh",
        },
    )

    text = cookie_file.read_text(encoding="utf-8")
    assert text.startswith("# Netscape HTTP Cookie File\n")
    assert "#HttpOnly_.bilibili.com\tTRUE\t/\tTRUE\t1817151742\tSESSDATA\tnew-sess\n" in text
    assert "\tsid\tkeep-me\n" in text
    assert "old-sess" not in text and "old-jct" not in text
    assert text.endswith(".bilibili.com\tTRUE\t/\tFALSE\t0\tac_time_value\tnew-refresh\n")

    token = parse_netscape_cookies(str(cookie_file))
    assert token["sessdata"] == "new-sess"
    assert token["bili_jct"] == "new-jct"
    assert token["dedeuserid"] == "42"
    assert token["buvid3"] == "old-buvid3"
    assert token["ac_time_value"] == "new-refresh"


def test_update_twice_does_not_duplicate_entries(tmp_path):
    cookie_file = write_cookie_file(tmp_path)

    update_netscape_cookies(str(cookie_file), {"ac_time_value": "first"})
    update_netscape_cookies(str(cookie_file), {"ac_time_value": "second"})

    text = cookie_file.read_text(encoding="utf-8")
    assert text.count("\tac_time_value\t") == 1
    assert "\tac_time_value\tsecond\n" in text


def test_update_ignores_empty_values(tmp_path):
    cookie_file = write_cookie_file(tmp_path)

    update_netscape_cookies(str(cookie_file), {"SESSDATA": "", "bili_jct": None})

    assert cookie_file.read_text(encoding="utf-8") == COOKIE_FILE


def test_update_falls_back_to_in_place_write(tmp_path, monkeypatch):
    # A bind-mounted file (docker-compose cookie.txt) cannot be replaced by rename.
    cookie_file = write_cookie_file(tmp_path)

    def refuse_replace(src, dst):
        raise OSError(16, "Device or resource busy")

    monkeypatch.setattr(parse_netscape.os, "replace", refuse_replace)

    update_netscape_cookies(str(cookie_file), {"SESSDATA": "new-sess"})

    assert "\tSESSDATA\tnew-sess\n" in cookie_file.read_text(encoding="utf-8")
    assert [p.name for p in tmp_path.iterdir()] == ["cookie.txt"]


def test_cookie_file_without_ac_time_value_keeps_config_value(tmp_path):
    cookie_file = write_cookie_file(tmp_path)
    config_file = tmp_path / "config.yaml"
    config_file.write_text(
        f"""
server: {{}}
storage: {{}}
token:
  ac_time_value: from-config
  cookie_file_path: {cookie_file}
feeds: {{}}
""",
        encoding="utf-8",
    )

    config = BiliPodConfig.from_yaml(str(config_file))
    assert config.token.ac_time_value == "from-config"
    assert config.token.cookie_file_path == str(cookie_file)

    update_netscape_cookies(str(cookie_file), {"ac_time_value": "from-cookie"})

    config = BiliPodConfig.from_yaml(str(config_file))
    assert config.token.ac_time_value == "from-cookie"


def test_update_credential_saves_refreshed_token(tmp_path):
    cookie_file = write_cookie_file(tmp_path)
    credential = FakeCredential()

    asyncio.run(update_credential(credential, cookie_file_path=str(cookie_file)))

    token = parse_netscape_cookies(str(cookie_file))
    assert token["sessdata"] == "new-sess"
    assert token["bili_jct"] == "new-jct"
    assert token["ac_time_value"] == "new-refresh"


def test_update_credential_without_refresh_leaves_file(tmp_path):
    cookie_file = write_cookie_file(tmp_path)

    asyncio.run(
        update_credential(
            FakeCredential(needs_refresh=False), cookie_file_path=str(cookie_file)
        )
    )

    assert cookie_file.read_text(encoding="utf-8") == COOKIE_FILE


def test_persist_credential_without_cookie_file():
    assert persist_credential(FakeCredential(), None) is False


def test_persist_credential_reports_write_failure(tmp_path):
    missing = tmp_path / "missing.txt"
    assert persist_credential(FakeCredential(), str(missing)) is False
