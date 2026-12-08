"""Sends one test message to check the Telegram setup (run from the 'Telegram test' workflow).
Never prints the token or the chat ID. On failure it explains which part is wrong."""
import os, sys, requests
tok, chat = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip(), os.environ.get("TELEGRAM_CHAT_ID", "").strip()
if not tok or not chat:
    sys.exit(f"Missing secret(s): {'TELEGRAM_BOT_TOKEN ' if not tok else ''}{'TELEGRAM_CHAT_ID' if not chat else ''}")
api = f"https://api.telegram.org/bot{tok}"
me = requests.get(f"{api}/getMe", timeout=20)
if not me.ok:
    sys.exit(f"CHECK 1 FAILED - the saved token is not valid ({me.status_code} {me.json().get('description', '')}). "
             "It may be an old (revoked) token or was pasted with a missing/extra character. Save the newest token from BotFather.")
print(f"CHECK 1 OK - the token belongs to the bot @{me.json()['result']['username']}")
print(f"CHECK 2 - chat ID looks like a number: {'yes' if chat.lstrip('-').isdigit() else 'NO (it should be digits only)'}")
up = requests.get(f"{api}/getUpdates", timeout=20).json().get("result", [])
froms = {str((u.get('message') or {}).get('chat', {}).get('id')) for u in up}
print(f"CHECK 3 - messages this bot has received recently: {len(up)}; one of them from the saved chat ID: {'yes' if chat in froms else 'no'}")
r = requests.post(f"{api}/getChat", timeout=20, json={"chat_id": chat}) if os.environ.get("TEST_SAMPLES", "").strip() else requests.post(f"{api}/sendMessage", timeout=20,
                  json={"chat_id": chat, "text": "BTC System connected. Setup alerts (S6, BD, TH, WR, S4, S1) and bias updates will arrive here. Research, not financial advice."})
if not r.ok:
    sys.exit(f"SEND FAILED - {r.status_code} {r.json().get('description', '')}. If 'chat not found': open @{me.json()['result']['username']} in Telegram and press Start, "
             "and check the chat ID is the Id from @userinfobot.")
print("Chat reachable." if os.environ.get("TEST_SAMPLES", "").strip() else "Test message sent.")

# optional: send TEST samples through the REAL live sending path (run.send: retries, rate limits, splitting, duplicate check)
import json, pathlib
sp = os.environ.get("TEST_SAMPLES", "").strip()
if sp:
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import run
    items = json.load(open(pathlib.Path(__file__).resolve().parent.parent / sp))
    stamp = __import__("datetime").datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
    for k, it in enumerate(items, 1):
        head = f"<i>TEST {k}/{len(items)} - {it['label']} - not a live signal</i>" if "<b>" in it["text"] else f"TEST {k}/{len(items)} ({stamp}) - {it['label']} - NOT a live signal"
        ok = run.send(f"{head}\n\n{it['text']}", False)
        print(f"sample {k}: {'delivered' if ok else 'FAILED'}")
