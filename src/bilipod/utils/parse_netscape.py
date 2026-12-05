import os
import tempfile
from typing import Dict, Mapping

# Cookie names written back after a credential refresh. ac_time_value is the
# refresh token; browsers keep it in localStorage rather than as a cookie, so
# bilipod stores it in the cookie file as an extra entry.
PERSISTED_COOKIE_NAMES = ("SESSDATA", "bili_jct", "DedeUserID", "ac_time_value")

_DEFAULT_DOMAIN = ".bilibili.com"
_HTTPONLY_PREFIX = "#HttpOnly_"


def _read_cookies(cookies_file: str) -> Dict[str, str]:
    with open(cookies_file, "r") as file:
        cookie_data = file.read()
    cookies = {}
    for line in cookie_data.strip().split("\n"):
        parts = line.split("\t")
        if len(parts) >= 7:
            cookies[parts[5]] = parts[6]
    return cookies


def parse_netscape_cookies(cookies_file: str):
    cookies = _read_cookies(cookies_file)

    # Create the YAML structure
    token_data = {
        "bili_jct": cookies.get("bili_jct", ""),
        "buvid3": cookies.get("buvid3", ""),
        "buvid4": cookies.get("buvid4", ""),  # optional
        "dedeuserid": cookies.get("DedeUserID", ""),
        "sessdata": cookies.get("SESSDATA", ""),
    }
    # Only override the config's ac_time_value when the cookie file has one,
    # so a freshly exported browser cookie file still uses the config value.
    if cookies.get("ac_time_value"):
        token_data["ac_time_value"] = cookies["ac_time_value"]
    return token_data


def update_netscape_cookies(cookies_file: str, values: Mapping[str, str]) -> None:
    """Replace cookie values in a Netscape cookie file, keeping other entries.

    Cookies in ``values`` that are missing from the file are appended. Empty
    values are ignored so a partial credential never blanks out the file.
    """
    pending = {name: str(value) for name, value in values.items() if value}
    if not pending:
        return

    with open(cookies_file, "r") as file:
        lines = file.read().split("\n")

    domain = _DEFAULT_DOMAIN
    for index, line in enumerate(lines):
        parts = line.split("\t")
        is_comment = line.startswith("#") and not line.startswith(_HTTPONLY_PREFIX)
        if len(parts) < 7 or is_comment:
            continue
        name = parts[5]
        if name == "SESSDATA":
            domain = parts[0]
            if domain.startswith(_HTTPONLY_PREFIX):
                domain = domain[len(_HTTPONLY_PREFIX) :]
        if name in pending:
            parts[6] = pending.pop(name)
            lines[index] = "\t".join(parts)

    # Drop trailing blank lines before appending, then end with one newline.
    while lines and lines[-1] == "":
        lines.pop()
    for name, value in pending.items():
        lines.append("\t".join([domain, "TRUE", "/", "FALSE", "0", name, value]))

    _write_file(cookies_file, "\n".join(lines) + "\n")


def _write_file(path: str, content: str) -> None:
    """Write ``content`` atomically when possible.

    A file bind-mounted into a container (as docker-compose does with
    cookie.txt) cannot be replaced by rename, so fall back to rewriting it in
    place.
    """
    directory = os.path.dirname(os.path.abspath(path))
    tmp_path = None
    try:
        fd, tmp_path = tempfile.mkstemp(prefix=".cookies-", dir=directory)
        with os.fdopen(fd, "w") as tmp:
            tmp.write(content)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.chmod(tmp_path, os.stat(path).st_mode & 0o777)
        os.replace(tmp_path, path)
        tmp_path = None
        return
    except OSError:
        pass
    finally:
        if tmp_path is not None and os.path.exists(tmp_path):
            os.unlink(tmp_path)

    with open(path, "w") as file:
        file.write(content)
        file.flush()
        os.fsync(file.fileno())
