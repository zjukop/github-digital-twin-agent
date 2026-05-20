from __future__ import annotations

import requests


class AlertSink:
    def notify(self, title: str, message: str) -> None:
        raise NotImplementedError


class NoopAlertSink(AlertSink):
    def notify(self, title: str, message: str) -> None:  # noqa: ARG002
        return


class TelegramAlertSink(AlertSink):
    def __init__(self, bot_token: str, chat_id: str, timeout: int = 10) -> None:
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.timeout = timeout

    def notify(self, title: str, message: str) -> None:
        text = f"*{title}*\n{message}"
        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        requests.post(
            url,
            json={"chat_id": self.chat_id, "text": text, "parse_mode": "Markdown"},
            timeout=self.timeout,
        ).raise_for_status()
