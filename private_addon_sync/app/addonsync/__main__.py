"""Entry point: python -m addonsync."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

from aiohttp import web

from .web import create_app


def main() -> None:
    data_dir = Path(os.environ.get("ADDONSYNC_DATA", "/data"))
    addons_dir = Path(os.environ.get("ADDONSYNC_ADDONS", "/addons"))
    options = json.loads((data_dir / "options.json").read_text())
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("aiohttp.access").setLevel(logging.WARNING)
    if not options.get("github_token"):
        logging.error("github_token is not set; the panel will show this until it is.")

    supervisor_token = os.environ.get("SUPERVISOR_TOKEN")
    app = create_app(
        options,
        data_dir,
        addons_dir,
        api=os.environ.get("ADDONSYNC_GITHUB_API", "https://api.github.com"),
        remote_base=os.environ.get("ADDONSYNC_GIT_BASE", "https://github.com"),
        supervisor_token=supervisor_token,
        ingress_only=bool(supervisor_token),
    )
    web.run_app(app, host="0.0.0.0" if supervisor_token else "127.0.0.1", port=8099, print=None)


if __name__ == "__main__":
    main()
