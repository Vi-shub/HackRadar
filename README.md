# Opportunity WhatsApp Bot

A daily WhatsApp digest of paid opportunities for a working professional in India, or for worldwide remote work. It searches seven categories, opens the source page, and keeps a result only when the page itself supports the claim.

Run it once on this PC. When that looks right, copy the same folder to the Linux server and let cron run it at 09:00 and 19:00 IST. There is no Google Cloud hosting.

## Accounts

Create these four. Put the keys in `.env`. Do not paste them into chat.

| Account | What to copy | Into |
|---|---|---|
| [Tavily](https://app.tavily.com/) | API key (`tvly-...`) | `TAVILY_API_KEY` |
| [Google AI Studio](https://aistudio.google.com/apikey) | API key | `GEMINI_API_KEY` |
| [Supabase](https://supabase.com/) | Project URL and the **service_role** key | `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` |
| [Twilio](https://www.twilio.com/whatsapp) | Account SID, auth token, sender, approved Content SID | `TWILIO_*` |

The Gemini key is from AI Studio. A Gemini chat subscription does not provide it. Leave the model as `gemini-3.5-flash-lite`. That free-tier model has room for two digests a day. Full Flash often does not: one digest can call it 14 times.

Twilio can wait until after the first dry run. A dry run never sends WhatsApp. A real daily message still needs an approved template, because the Sandbox cannot send this custom digest.

## 1. Database

In the Supabase SQL Editor, paste and run [`sql/schema.sql`](sql/schema.sql). Copy the project URL and the `service_role` key from **Project Settings → API**. The anon key is the wrong key.

## 2. Try it on this PC

```powershell
copy .env.example .env
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m app.cli --check
```

Fill `TAVILY_API_KEY`, `GEMINI_API_KEY`, `SUPABASE_URL`, and `SUPABASE_SERVICE_ROLE_KEY`. Leave `DRY_RUN=true`. `--check` names whatever is still empty and does not print the values. Twilio can stay empty for this run.

```powershell
.\.venv\Scripts\python.exe -m app.cli --slot morning
```

This searches, fetches pages, asks Gemini for quotes, and inserts new rows in Supabase. It does not send WhatsApp and it does not mark rows as sent. Open `opportunities` and compare one row with the real page. Calls are spaced about 7 seconds apart so the free tier is not burst. A full run can take several minutes.

`Verified 0 candidates` means the search ran and the pages did not contain the required quotes. That is a normal result.

A page is saved only when it loads, applications are open or rolling, a verbatim quote supports working professionals, a verbatim quote supports India or worldwide remote, the payout is real money, and the deadline is still ahead. Credits, hardware, and invented facts are dropped.

## 3. Send on WhatsApp later

Submit this template in Twilio **Messaging → Content Template Builder** and wait until it is approved:

```text
Your developer opportunities digest for {{1}} has {{2}}.

{{3}}

Reply STOP to stop these updates.
```

Put the `HX...` SID in `TWILIO_CONTENT_SID`. Then record your number:

```powershell
.\.venv\Scripts\python.exe -m app.cli --subscribe
```

Set `DRY_RUN=false` only after a saved row matches its page, the template is approved, and `--subscribe` has been run. The next command sends:

```powershell
.\.venv\Scripts\python.exe -m app.cli --slot morning
```

## 4. Linux cron

On the server, install Python 3.11 or newer, copy this folder to `/opt/opportunity-bot`, and copy the same `.env`. Then:

```bash
cd /opt/opportunity-bot
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
chmod 600 .env
.venv/bin/python -m app.cli --check
.venv/bin/python -m app.cli --slot morning
```

Check the clock with `timedatectl`. If it says `Asia/Kolkata`, install [`deploy/crontab.example`](deploy/crontab.example):

```bash
crontab deploy/crontab.example
```

If the clock is UTC, change the two lines to `30 3` and `30 13` before installing. The server can be headless. It needs outbound HTTPS and it needs to be running at 09:00 and 19:00 IST.

The STOP webhook is optional. Leave `PUBLIC_WEBHOOK_URL` empty until the server has a public HTTPS address. Until then, opt in and opt out with `--subscribe` and the `subscribers` table. When you do expose it:

```bash
.venv/bin/python -m uvicorn app.webhook:app --host 0.0.0.0 --port 8080
```

Point Twilio's WhatsApp inbound webhook at `https://YOUR-SERVER/twilio/whatsapp`.

## Failure notes

- Missing `GEMINI_API_KEY`: the key is still the placeholder. Run `--check`.
- All Tavily searches failed: the Tavily key is wrong or the account is out of credit. The run stops instead of sending an empty digest.
- Gemini `429`: the free-tier minute or daily cap was hit. The bot retries three times, then skips that page.
- Twilio 63016: the template is not approved, or the Content SID is wrong.
- Recipient is not opted in: run `--subscribe`.
