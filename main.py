"""Application entry point for local, container, and platform deployments."""

import os

import uvicorn

from src.eon.api import create_app

app = create_app()


def main() -> None:
    uvicorn.run(
        "main:app",
        host=os.getenv("EON_HOST", "127.0.0.1"),
        port=int(os.getenv("EON_PORT", "8000")),
        reload=os.getenv("EON_RELOAD", "false").lower() == "true",
    )


if __name__ == "__main__":
    main()
