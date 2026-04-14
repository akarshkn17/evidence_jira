from __future__ import annotations

import argparse
from pathlib import Path

from playwright.sync_api import sync_playwright


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Open Jira in a real browser session and save Playwright storage state."
    )
    parser.add_argument(
        "--url",
        required=True,
        help="Jira base URL, for example https://your-domain.atlassian.net",
    )
    parser.add_argument(
        "--output",
        default="jira-storage-state.json",
        help="Path to write the Playwright storage state JSON file.",
    )
    parser.add_argument(
        "--browser",
        default="chromium",
        choices=["chromium", "firefox", "webkit"],
        help="Playwright browser engine to launch.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    output_path = Path(args.output).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as playwright:
        browser_launcher = getattr(playwright, args.browser)
        browser = browser_launcher.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()

        print(f"Opening Jira login page: {args.url}")
        page.goto(args.url, wait_until="domcontentloaded")
        print("Complete the Jira login in the opened browser window.")
        input("Press Enter here after the Jira page is fully logged in...")

        context.storage_state(path=str(output_path))
        print(f"Saved storage state to: {output_path}")

        browser.close()


if __name__ == "__main__":
    main()
