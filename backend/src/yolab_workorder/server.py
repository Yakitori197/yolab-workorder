"""Run one API process with an optional, separate metrics listener."""

import os
from threading import Thread

import uvicorn

from .api import app, management


def serve():
    if os.getenv("METRICS_TOKEN"):
        Thread(
            target=uvicorn.run,
            args=(management,),
            kwargs={
                "host": "127.0.0.1",
                "port": 9100,
                "access_log": False,
                "proxy_headers": False,
            },
            daemon=True,
        ).start()
    uvicorn.run(app, host="127.0.0.1", port=8000, access_log=False, proxy_headers=False)


if __name__ == "__main__":
    serve()
