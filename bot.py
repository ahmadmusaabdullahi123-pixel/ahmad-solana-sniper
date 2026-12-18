
import os
import json
import time
import requests
from dotenv import load_dotenv

load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

MIN_LIQUIDITY_USD = 10000
MIN_VOLUME_USD = 5000

DEX_API = "https://api.dexscreener.com"
SEEN_FILE = "seen.json"


def load_seen():
    try:
        with open(SEEN_FILE, "r") as f:
            return set(json.load(f))
    except (FileNotFoundError, json.JSONDecodeError):
        return set()


def save_seen(seen):
    with open(SEEN_FILE, "w") as f:
        json.dump(list(seen), f)


def send_telegram(message):
    url = (
        f"https://api.telegram.org/bot"
        f"{TELEGRAM_BOT_TOKEN}/sendMessage"
    )
    response = requests.post(
        url,
        data={
            "chat_id": TELEGRAM_CHAT_ID,
            "text": message
        },
        timeout=20
    )
    response.raise_for_status()


def scan_tokens():
    response = requests.get(
        f"{DEX_API}/token-profiles/latest/v1",
        timeout=20
    )
    response.raise_for_status()

    profiles = response.json()
    seen = load_seen()

    for token in profiles:
        if token.get("chainId") != "solana":
            continue

        address = token.get("tokenAddress")
        if not address or address in seen:
            continue

        try:
            url = f"{DEX_API}/token-pairs/v1/solana/{address}"
            result = requests.get(url, timeout=20)
            result.raise_for_status()
            pairs = result.json()

            if not isinstance(pairs, list) or not pairs:
                continue

            pair = max(
                pairs,
                key=lambda p: float(
                    (p.get("liquidity") or {}).get("usd") or 0
                )
            )

            liquidity = float(
                (pair.get("liquidity") or {}).get("usd") or 0
            )
            volume = float(
                (pair.get("volume") or {}).get("h24") or 0
            )

            txns = (pair.get("txns") or {}).get("h24") or {}
            buys = int((txns.get("buys") or 0))
            sells = int((txns.get("sells") or 0))

            if liquidity < MIN_LIQUIDITY_USD:
                continue

            if volume < MIN_VOLUME_USD:
                continue

            if buys + sells < 20:
                continue

            base = pair.get("baseToken") or {}
            symbol = base.get("symbol", "Unknown")
            name = base.get("name", "Unknown")
            price = pair.get("priceUsd", "Unknown")
            dex_url = pair.get("url", "N/A")

            message = (
                "🚨 SOLANA MEMECOIN SIGNAL 🚨\n\n"
                f"Name: {name}\n"
                f"Symbol: {symbol}\n"
                f"Price: ${price}\n"
                f"Liquidity: ${liquidity:,.2f}\n"
                f"24h Volume: ${volume:,.2f}\n"
                f"Buys: {buys}\n"
                f"Sells: {sells}\n\n"
                f"Contract:\n{address}\n\n"
                f"Chart: {dex_url}\n\n"
                "⚠️ Signal only. Not a buy instruction.\n"
                "Rug-pull safety is NOT guaranteed."
            )

            send_telegram(message)
            seen.add(address)
            save_seen(seen)

            print(f"Signal sent: {symbol}")

        except requests.RequestException as error:
            print(f"Network error: {error}")

        except (ValueError, TypeError, KeyError) as error:
            print(f"Token data error: {error}")


if __name__ == "__main__":
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        raise SystemExit(
            "Please configure Telegram credentials in .env"
        )

    print("Ahmad Solana Sniper Bot started!")

    while True:
        try:
            scan_tokens()
        except requests.RequestException as error:
            print(f"Scanner error: {error}")

        time.sleep(60)

