"""uvicorn under pyinstrument for the whole process lifetime, used by make profile.

The app is imported before the profiler starts, so imports are not in the profile.
async_mode="disabled": the main thread is sampled as is, time in the selector is the
event loop waiting for sockets. The session is saved on graceful shutdown (SIGTERM).
"""

import os
import signal

import uvicorn
from pyinstrument import Profiler

from app.main import app
from scripts.run_load import PORT

INTERVAL_SECONDS = 0.001


def main() -> None:
    profiler = Profiler(interval=INTERVAL_SECONDS, async_mode="disabled")
    # uvicorn re-raises the captured SIGTERM after shutdown; with the default
    # handler the process would die before the session is saved.
    signal.signal(signal.SIGTERM, lambda signum, frame: None)
    profiler.start()
    try:
        uvicorn.run(app, host="127.0.0.1", port=PORT)
    finally:
        session = profiler.stop()
        session.save(os.environ["PROFILE_SESSION"])


if __name__ == "__main__":
    main()
