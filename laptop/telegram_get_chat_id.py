"""
telegram_get_chat_id.py - finds your Telegram "chat id" for SmartEye alerts.

Steps:
  1. In Telegram, open @BotFather, send /newbot, follow the questions,
     and copy the token it gives you (looks like 123456789:ABCdef...).
  2. Open your new bot in Telegram and send it any message (e.g. "hi").
  3. Run:  python telegram_get_chat_id.py   and paste the token when asked.
  4. Copy the printed chat id + token into config.py.
"""
import requests

token = input("Paste your bot token: ").strip()
reply = requests.get(f"https://api.telegram.org/bot{token}/getUpdates", timeout=15).json()

if not reply.get("ok"):
    print("Telegram said:", reply.get("description", reply), "- is the token correct?")
elif not reply["result"]:
    print("No messages found. Send any message to your bot in Telegram, then run this again.")
else:
    seen = set()
    for update in reply["result"]:
        chat = (update.get("message") or update.get("channel_post") or {}).get("chat")
        if chat and chat["id"] not in seen:
            seen.add(chat["id"])
            name = chat.get("first_name") or chat.get("title") or ""
            print(f"chat id: {chat['id']}   ({name})")
    print("\nPut these in config.py:")
    print(f'TELEGRAM_TOKEN = "{token}"')
    print('TELEGRAM_CHAT_ID = "<one of the chat ids above>"')
