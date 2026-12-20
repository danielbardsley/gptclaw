"""Only the reviewed web service and one-shot migration modes are supported."""

import os
import sys

import uvicorn

from .api import create_app
from .config import Settings
from .mail import Mail
from .migrate import migrate, rotate


def main() -> None:
    """Honor the task command, suppress raw configuration exceptions."""
    if sys.argv[1:] == ["migrate"]:
        migrate(os.environ)
    elif sys.argv[1:] == ["rotate"]:
        rotate(os.environ)
    elif sys.argv[1:] == ["serve"]:
        settings = Settings.load(os.environ)
        app = create_app(settings, Mail(settings))
        # Public tasks bind inside the private ECS network.
        interface = "127.0.0.1"
        if not settings.db.development:
            interface = "0.0.0.0"  # nosec B104
        uvicorn.run(
            app,
            host=interface,
            port=8080,
            access_log=False,
            log_level="critical",
            proxy_headers=False,
            limit_concurrency=24,
            timeout_keep_alive=5,
        )
    else:
        raise ValueError("task command")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit("Pilot operation failed. Reconcile the selected target.")
