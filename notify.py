"""Send alerts to Telegram. Reads the bot token and chat id from the environment
(set as GitHub Actions secrets TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID). Never
hardcode these values here.
"""
import os

import requests

TELEGRAM_API = "https://api.telegram.org/bot{token}/sendMessage"


def _credentials():
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID must be set as repository secrets."
        )
    return token, chat_id


def send_message(text):
    token, chat_id = _credentials()
    resp = requests.post(
        TELEGRAM_API.format(token=token),
        data={
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": False,
        },
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json()


def format_listing_alert(listing, flags, price_drop_from=None):
    price = listing.get("price")
    price_str = f"{price:.0f}€" if price is not None else "price unknown"
    if price_drop_from is not None:
        price_str = f"{price_drop_from:.0f}€ → {price_str} 📉"

    lines = [
        f"🏠 <b>{listing.get('title') or 'New listing'}</b>",
        f"{price_str} · {listing.get('source')}",
    ]
    if listing.get("district"):
        lines.append(f"Area: {listing['district']}")
    if listing.get("size_m2"):
        lines.append(f"{listing['size_m2']:.0f} m²")
    if listing.get("bedrooms") is not None:
        lines.append(f"{listing['bedrooms']} bedroom(s)")
    if flags:
        lines.append("· " + " · ".join(flags))
    if listing.get("url"):
        lines.append(listing["url"])
    return "\n".join(lines)


def notify_listing(listing, flags, price_drop_from=None):
    send_message(format_listing_alert(listing, flags, price_drop_from=price_drop_from))


def notify_text(text):
    send_message(text)
