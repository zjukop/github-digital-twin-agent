from __future__ import annotations

import logging

from github_digital_twin.config import Settings
from github_digital_twin.pipeline import DigitalTwinPipeline


def main() -> None:
    settings = Settings.from_env()
    settings.ensure_directories()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    pipeline = DigitalTwinPipeline(settings)
    pipeline.run_cycle()


if __name__ == "__main__":
    main()
