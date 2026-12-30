
import os
import re
import hashlib
import requests
from datetime import datetime
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

URL = "https://www.milehighcomics.com/highgrade/main.html"
WEBHOOK = os.environ["DISCORD_WEBHOOK_URL"]
STATE_FILE = "state.txt"


class InventoryParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = {}

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return

        href = dict(attrs).get("href")
        if not href:
            return

        link = urljoin(URL, href)
        parsed = urlparse(link)

        if parsed.hostname not in (
            "www.milehighcomics.com",
            "milehighcomics.com"
        ):
            return

        match = re.fullmatch(
            r"/highgrade/(\d{6})high\.html",
            parsed.path,
            re.IGNORECASE
        )

        if match:
            try:
                date = datetime.strptime(
                    match.group(1), "%m%d%y"
                )
                self.links[date] = link
            except ValueError:
                pass


def sha256(s):
    return hashlib.sha256(
        s.encode("utf-8", errors="ignore")
    ).hexdigest()


def post(msg):
    r = requests.post(
        WEBHOOK,
        json={
            "content": msg,
            "allowed_mentions": {"parse": []}
        },
        timeout=20
    )

    if not r.ok:
        raise RuntimeError(
            f"Discord returned HTTP {r.status_code}"
        )


def main():
    r = requests.get(
        URL,
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=30
    )
    r.raise_for_status()

    parser = InventoryParser()
    parser.feed(r.text)

    if not parser.links:
        raise RuntimeError(
            "No dated inventory links found. State preserved."
        )

    latest_date = max(parser.links)
    latest_url = parser.links[latest_date]
    date_label = latest_date.strftime("%B %d, %Y")

    print(f"Latest inventory: {date_label}")
    print(f"Latest link: {latest_url}")

    current = sha256(r.text)

    old = None
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            old = f.read().strip()
    except FileNotFoundError:
        pass

    if not old:
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            f.write(current)
        print("Initial state saved.")
        return

    if current == old:
        print("No changes detected.")
        return

    message = (
        "**🚨 MILE HIGH INVENTORY UPDATE**\n"
        f"Latest inventory: {date_label}\n\n"
        f"[Browse latest inventory]({latest_url})\n"
        f"[Browse complete premium inventory]({URL})"
    )

    post(message)

    with open(STATE_FILE, "w", encoding="utf-8") as f:
        f.write(current)

    print("Discord notification sent.")


if __name__ == "__main__":
    main()
