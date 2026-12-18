"""make watch-deploy: poll /version and /ready once a second during a deploy.

Writes time, status codes and sha to the console and to WATCH_LOG
(watch-deploy.log by default). Stops when the sha has changed and /ready
returned 200 ten times in a row, or after 10 minutes.
"""

import os
import sys
import time
from datetime import UTC, datetime

from scripts.staging import get, staging_url

INTERVAL_SECONDS = 1
READY_IN_A_ROW = 10
LIMIT_SECONDS = 600
REQUEST_TIMEOUT_SECONDS = 5


def main() -> int:
    url = staging_url()
    log_path = os.environ.get("WATCH_LOG", "watch-deploy.log")
    started = time.monotonic()
    first_sha: str | None = None
    new_sha_seen = False
    ready_in_a_row = 0
    polls = no_answer = old_after_new = 0
    with open(log_path, "w") as log:

        def write(line: str) -> None:
            print(line, flush=True)
            log.write(line + "\n")
            log.flush()

        write(f"watching {url}")
        while time.monotonic() - started < LIMIT_SECONDS:
            tick = time.monotonic()
            version_status, body = get(f"{url}/version", REQUEST_TIMEOUT_SECONDS)
            ready_status, _ = get(f"{url}/ready", REQUEST_TIMEOUT_SECONDS)
            sha = str(body.get("sha")) if body else "-"
            polls += 1
            if version_status != "200" or ready_status != "200":
                no_answer += 1
            if first_sha is None and sha != "-":
                first_sha = sha
            changed = first_sha is not None and sha not in ("-", first_sha)
            if changed:
                new_sha_seen = True
            elif new_sha_seen and sha == first_sha:
                old_after_new += 1
            ready_in_a_row = (
                ready_in_a_row + 1 if changed and ready_status == "200" else 0
            )
            now = datetime.now(UTC).strftime("%H:%M:%S")
            write(f"{now} version={version_status} ready={ready_status} sha={sha[:7]}")
            if ready_in_a_row >= READY_IN_A_ROW:
                break
            time.sleep(max(0.0, INTERVAL_SECONDS - (time.monotonic() - tick)))

        done = ready_in_a_row >= READY_IN_A_ROW
        write(
            f"{'DONE' if done else 'TIMEOUT'} after {time.monotonic() - started:.0f}s: "
            f"{polls} polls, {no_answer} without 200 on /version or /ready, "
            f"{old_after_new} with the old sha after the new one appeared"
        )
    return 0 if done else 1


if __name__ == "__main__":
    sys.exit(main())
