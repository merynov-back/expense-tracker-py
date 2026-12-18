"""HTTP helpers shared by verify_staging.py and watch_deploy.py (stdlib only)."""

import json
import os
import urllib.error
import urllib.request

DEFAULT_STAGING_URL = "https://expense-tracker-py-jnxv.onrender.com"


def staging_url() -> str:
    return os.environ.get("STAGING_URL", DEFAULT_STAGING_URL).rstrip("/")


def get(url: str, timeout: float) -> tuple[str, dict[str, object] | None]:
    """(status, json body): status is the HTTP code or ERR when there is no answer."""
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return str(response.status), json.loads(response.read())
    except urllib.error.HTTPError as exc:
        return str(exc.code), None
    except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError):
        return "ERR", None
