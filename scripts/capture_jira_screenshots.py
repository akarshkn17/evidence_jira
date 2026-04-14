from __future__ import annotations

import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Capture Jira screenshots for a prepared target list."
    )
    parser.add_argument(
        "--storage-state",
        required=True,
        help="Path to Playwright storage state JSON.",
    )
    parser.add_argument(
        "--output-dir",
        required=True,
        help="Directory to write screenshot files into.",
    )
    parser.add_argument("--browser", default="chromium", choices=["chromium", "firefox", "webkit"])
    parser.add_argument("--headless", action="store_true", help="Run browser in headless mode.")
    parser.add_argument(
        "--navigation-timeout-seconds",
        type=int,
        default=30,
        help="Navigation timeout in seconds.",
    )
    parser.add_argument(
        "--targets-file",
        required=True,
        help="JSON file containing screenshot targets with name/url/filename.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    output_dir = Path(args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    targets = json.loads(Path(args.targets_file).read_text(encoding="utf-8"))
    metadata: list[dict[str, str]] = []

    with sync_playwright() as playwright:
        browser_launcher = getattr(playwright, args.browser)
        browser = browser_launcher.launch(headless=args.headless)
        context = browser.new_context(storage_state=args.storage_state)
        context.set_default_navigation_timeout(args.navigation_timeout_seconds * 1000)

        try:
            for target in targets:
                page = context.new_page()
                page.goto(target["url"], wait_until="domcontentloaded")
                try:
                    page.wait_for_load_state("networkidle", timeout=5000)
                except Exception:
                    pass
                page.wait_for_timeout(2000)
                screenshot_path = output_dir / target["filename"]
                page.screenshot(path=str(screenshot_path), full_page=True)
                page.close()
                metadata.append(
                    {
                        "name": target["name"],
                        "url": target["url"],
                        "local_path": str(screenshot_path.resolve()),
                    }
                )
        finally:
            context.close()
            browser.close()

    print(json.dumps({"status": "completed", "metadata": metadata}))


if __name__ == "__main__":
    main()
