"""Run the GLaDOS daily check-in task."""

from __future__ import annotations

import os
import sys
from math import isfinite
from typing import Any

import cloudscraper

CHECKIN_URL = "https://railgun.info/api/user/checkin"
STATUS_URL = "https://railgun.info/api/user/status"
BASE_URL = "https://railgun.info"
REFERER = CHECKIN_URL
TOKEN = "railgun.info"
TIMEOUT_SECONDS = 30
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/86.0.4240.75 Safari/537.36"
)
POINT_COMPONENTS = {
    "base": "base",
    "level": "plan",
    "streak": "streak",
    "cable": "cable",
    "lucky": "lucky",
    "site": "site",
    "exitIp": "exitIp",
}


def get_cookie() -> str:
    """Read the GLaDOS cookie from the environment."""
    cookie = os.getenv("COOKIE", "").strip()
    if not cookie:
        raise RuntimeError("Missing required environment variable: COOKIE")
    return cookie


def build_headers(cookie: str) -> dict[str, str]:
    """Build the headers shared by the GLaDOS API requests."""
    return {
        "content-type": "application/json;charset=UTF-8",
        "cookie": cookie,
        "origin": BASE_URL,
        "referer": REFERER,
        "user-agent": USER_AGENT,
    }


def read_json(response: Any) -> dict[str, Any]:
    """Validate an HTTP response and return its JSON body."""
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, dict):
        raise RuntimeError("Unexpected response format from GLaDOS")
    return data


def format_point_breakdown(checkin_data: dict[str, Any]) -> str:
    """Format only the known numeric fields from Railgun's settlement."""
    for key in ("breakdown", "settlement"):
        settlement = checkin_data.get(key)
        if not isinstance(settlement, dict):
            continue

        components = []
        for field, label in POINT_COMPONENTS.items():
            value = settlement.get(field)
            if type(value) is int or (isinstance(value, float) and isfinite(value)):
                components.append(f"{label}={value}")
        if components:
            return ", ".join(components)

    return "no itemized points returned by Railgun."


def check_in() -> None:
    """Perform check-in and print the result."""
    scraper = cloudscraper.create_scraper(disableCloudflareV1=True)
    headers = build_headers(get_cookie())

    checkin_response = scraper.post(
        CHECKIN_URL,
        headers=headers,
        json={"token": TOKEN},
        timeout=TIMEOUT_SECONDS,
    )
    checkin_data = read_json(checkin_response)
    message = checkin_data.get("message")
    if message:
        print(message)
    if checkin_data.get("code") == 0:
        print(f"Point breakdown: {format_point_breakdown(checkin_data)}")

    status_response = scraper.get(
        STATUS_URL,
        headers=headers,
        timeout=TIMEOUT_SECONDS,
    )
    status_data = read_json(status_response)
    status_detail = status_data.get("data") or {}
    left_days = (
        status_detail.get("leftDays") if isinstance(status_detail, dict) else None
    )
    if left_days is not None:
        print(left_days)


def start() -> None:
    """Backward-compatible entry point used by older deployments."""
    check_in()


def main_handler(event: object, context: object) -> None:
    """Tencent Cloud SCF compatible entry point."""
    del event, context
    check_in()


def main() -> int:
    try:
        check_in()
    except Exception as exc:
        print(f"Check-in failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
