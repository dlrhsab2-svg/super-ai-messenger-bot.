# SUPER AI BOT — Messenger starter

A starter webhook for a Facebook Page's Messenger Platform, written in Python + Flask.

## Included in this first version

- Meta webhook verification (`GET /webhook`)
- Incoming text-message handling (`POST /webhook`)
- Messenger Send API replies
- Basic help/menu commands
- Event listing
- Admin-only event creation command
- Optional OpenAI-compatible AI endpoint adapter
- Optional Meta webhook signature verification when `APP_SECRET` is configured

## Local setup

1. Install Python 3.11+.
2. Create a virtual environment.
3. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

4. Copy `.env.example` to `.env`, then fill in the values.
5. Load environment variables using your preferred method, then run:

   ```bash
   python app.py
   ```

For local webhook testing, you need a public HTTPS tunnel or a deployed HTTPS host.

## Admin event command

After setting `ADMIN_PSID` to the page-scoped ID of the trusted administrator, send:

`!add 2026-12-25 | عنوان الفعالية | تفاصيل الفعالية`

Then users can send `فعاليات` to see saved events.

## Deploy on Render (testing)

1. Push this repository to GitHub.
2. In Render, create a new Web Service and connect the repository.
3. Use build command `pip install -r requirements.txt`.
4. Use start command `gunicorn app:app`.
5. Add secrets in Render Environment settings:
   - `PAGE_ACCESS_TOKEN`
   - `VERIFY_TOKEN`
   - `APP_SECRET`
   - `ADMIN_PSID`
   - AI settings only if you configure an AI provider.
6. Deploy and copy the HTTPS service URL.
7. In Meta Developers, configure the Page webhook URL as:
   `https://YOUR-SERVICE.onrender.com/webhook`
   and use the same `VERIFY_TOKEN`.
8. Subscribe the Page to the `messages` webhook field.

## Important production notes

- Never commit `.env`, access tokens, app secrets, or AI keys to GitHub.
- Keep `APP_SECRET` configured so webhook signatures are checked.
- Meta may restrict standard-access apps to app-role users until App Review and required permissions are approved.
- Follow Meta's messaging policies and user-initiated messaging windows. Do not send unsolicited bulk messages.
- Render's free web services can sleep after inactivity and have ephemeral local filesystems. This starter uses SQLite, so its event database is suitable for local testing only. Before relying on it, migrate events to a persistent database.
- Free hosting is best for learning/testing, not guaranteed always-on production service.


## Developer greeting and admin identity

Set `ADMIN_PSID` to the Page-Scoped ID (PSID) of the developer's personal Messenger account.
When that account sends a greeting, the bot replies:

`مرحباً بك المطور منتصر 👑💙`

The developer can send `أوامر المطور` to see the currently implemented admin commands.
Do not use a Facebook profile ID or username in place of the PSID. Keep this value private
in the hosting provider's environment settings, not in committed source code.


## Developer identity and greeting

1. Deploy the bot and connect the Messenger webhook.
2. From the personal Messenger account you want to make the developer, send `معرفي` to the Page.
3. The bot replies with that account's Page-Scoped ID (PSID).
4. Add that value as `ADMIN_PSID` in the hosting provider's Environment settings, then redeploy.
5. Send `مرحبا` to receive: `مرحباً بك المطور منتصر 👑💙`.
6. Send `أوامر المطور` to see the implemented admin commands.

The PSID is an identifier, not a password. Keep it in hosting environment settings, not public source code.


## Custom dot-command menu

Send a single period `.` (or `.اوامر`) to display:
- `.ترحيب`
- `.زواج [name]`
- `.طرد` (comedic text only; it does not remove anyone)
- `.تخيل [topic]`
- `.المطور` — identifies the developer as **منتصر الفخم**

Note: these are text commands in a Messenger Page conversation. The `.طرد` command is deliberately only a joke; Messenger's Page bot integration does not grant a general ability to remove people from arbitrary chats.
