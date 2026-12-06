import asyncio

from src.bilipod.utils import login as login_module
from src.bilipod.utils.config_parser import BiliPodConfig


def _config(tmp_path):
    config_file = tmp_path / "config.yaml"
    config_file.write_text(
        """
server: {}
storage: {}
token:
  bili_jct: "jct"
  buvid3: "buvid3"
  dedeuserid: "42"
  sessdata: "sess"
  ac_time_value: "ac"
login: {}
feeds: {}
""",
        encoding="utf-8",
    )
    return BiliPodConfig.from_yaml(str(config_file))


def test_network_error_while_validating_token_does_not_exit(tmp_path, monkeypatch):
    """A DNS/network failure must not kill the service at startup."""

    async def boom(self):
        raise OSError("[Errno -3] Temporary failure in name resolution")

    monkeypatch.setattr(login_module.Credential, "check_valid", boom, raising=True)

    credential = asyncio.run(login_module.get_credential(config=_config(tmp_path)))

    assert credential.dedeuserid == "42"
    assert credential.sessdata == "sess"
