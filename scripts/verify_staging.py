"""make verify-staging: compare /version on staging with origin/main.

STAGING_URL overrides the default address. Render free sleeps when idle, so the
script waits up to 90 seconds for the service to wake up.
"""

import subprocess
import sys
import time

from scripts.staging import get, staging_url

WAKE_UP_SECONDS = 90


def main() -> int:
    url = staging_url()
    expected = subprocess.run(
        ["git", "rev-parse", "origin/main"], check=True, capture_output=True, text=True
    ).stdout.strip()
    deadline = time.monotonic() + WAKE_UP_SECONDS
    status, body = get(f"{url}/version", timeout=30)
    while status != "200" and time.monotonic() < deadline:
        time.sleep(3)
        status, body = get(f"{url}/version", timeout=30)
    actual = (
        str(body.get("sha")) if status == "200" and body else f"no answer ({status})"
    )
    result = "OK" if actual == expected else "FAIL"
    print(f"{result} {url}: staging={actual} origin/main={expected}")
    return 0 if result == "OK" else 1


if __name__ == "__main__":
    sys.exit(main())
