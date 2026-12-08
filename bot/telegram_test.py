"""Sends one test message to check the Telegram setup (run from the 'Telegram test' workflow). Never prints the token."""
import os, sys, requests
tok, chat = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip(), os.environ.get("TELEGRAM_CHAT_ID", "").strip()
if not tok or not chat:
    sys.exit(f"Missing secret(s): {'TELEGRAM_BOT_TOKEN ' if not tok else ''}{'TELEGRAM_CHAT_ID' if not chat else ''}")
r = requests.post(f"https://api.telegram.org/bot{tok}/sendMessage", timeout=20,
                  json={"chat_id": chat, "text": "BTC System connected. Setup alerts (S6, BD, TH, WR, S4, S1) and bias updates will arrive here. Research, not financial advice."})
if not r.ok:
    sys.exit(f"Telegram refused: {r.status_code} {r.json().get('description', '')}")
print("Test message sent.")
