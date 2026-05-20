from __future__ import annotations

import logging
import time

from .alerts import NoopAlertSink, TelegramAlertSink
from .config import Settings
from .pipeline import DigitalTwinPipeline


def configure_logging(log_path: str) -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(log_path, encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )


def run_forever(settings: Settings) -> None:
    alert_sink = NoopAlertSink()
    if settings.alert_channel == "telegram" and settings.telegram_bot_token and settings.telegram_chat_id:
        alert_sink = TelegramAlertSink(settings.telegram_bot_token, settings.telegram_chat_id)

    pipeline = DigitalTwinPipeline(settings)
    logger = logging.getLogger(__name__)
    logger.info(
        "GitHub digital twin started. dry_run=%s brain_mode=%s model=%s base_url=%s",
        settings.dry_run,
        settings.brain_mode,
        settings.openai_model,
        bool(settings.openai_base_url),
    )
    while True:
        try:
            pipeline.run_cycle()
        except Exception as exc:  # noqa: BLE001
            logger.exception("Cycle failed: %s", exc)
            try:
                alert_sink.notify("GitHub Digital Twin Error", str(exc))
            except Exception:  # noqa: BLE001
                logger.exception("Failed to send alert")
        time.sleep(max(30, settings.poll_interval_seconds))


def main() -> None:
    settings = Settings.from_env()
    settings.ensure_directories()
    configure_logging(str(settings.log_path))
    run_forever(settings)


if __name__ == "__main__":
    main()
