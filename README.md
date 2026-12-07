# HackRadar

A daily email digest of paid opportunities for a working professional in India, or for worldwide remote work. It searches seven categories, opens the source page, and keeps a result only when the page itself supports the claim. The message is sent from your own Gmail account. There is no Twilio or WhatsApp fee.

Run it once on this PC. When that looks right, run it on the Linux server at 09:00, 15:00, and 21:00 IST. There is no Google Cloud hosting. Each run adds new opportunities to a queue and tries to send 10. If there are fewer than 10 new ones, earlier ones are included so the email is not empty. A line marked "Sent before" was already mailed. Nothing is sent only when the queue has never saved an opportunity.

## Accounts

Create these four. Put the keys in `.env`. Do not paste them into chat.

| Account | What to copy | Into |
|---|---|---|
| [Tavily](https://app.tavily.com/) | API key (`tvly-...`) | `TAVILY_API_KEY` |
| [Google AI Studio](https://aistudio.google.com/apikey) | API key | `GEMINI_API_KEY` |
| [Supabase](https://supabase.com/) | Project URL and the **secret** key (`sb_secret_...`) | `SUPABASE_URL`, `SUPABASE_SECRET_KEY` |
| Gmail | Your address and a Google App Password | `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD` |

The Gemini key is from AI Studio. A Gemini chat subscription does not provide it. The first model is `gemini-3.5-flash-lite`. If Google returns "service unavailable" for that model, the same key tries `gemini-3.1-flash-lite` and then `gemini-2.5-flash-lite`. No second Google account is required. Full Flash often does not fit a digest: one run can call the model many times.

Gmail can wait until after the first dry run. A dry run never sends mail. Two emails a day is inside the free Gmail limit.

## 1. Database

In the Supabase SQL Editor, paste and run [`sql/schema.sql`](sql/schema.sql). Copy the project URL and the secret key from **Project Settings → API Keys**. The secret key starts with `sb_secret_`. The publishable key (`sb_publishable_...`) is the wrong one.

## 2. Try it on this PC

```powershell
copy .env.example .env
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m app.cli --check
```

Fill `TAVILY_API_KEY`, `GEMINI_API_KEY`, `SUPABASE_URL`, and `SUPABASE_SECRET_KEY`. Leave `DRY_RUN=true`. `--check` names whatever is still empty and does not print the values. Gmail can stay empty for this run.

```powershell
.\.venv\Scripts\python.exe -m app.cli --slot morning
```

This searches, fetches pages, asks Gemini for quotes, and inserts new rows in Supabase. It does not send email and it does not mark rows as sent. Open `opportunities` and compare one row with the real page. Calls are spaced about 7 seconds apart so the free tier is not burst. A full run can take several minutes.

`Verified 0 candidates` means the search ran and the pages did not contain the required quotes. That is a normal result.

A page is saved only when it loads, applications are open or rolling, a verbatim quote supports working professionals, a verbatim quote supports India or worldwide remote, the payout is real money, and the deadline is still ahead. Credits, hardware, and invented facts are dropped.

## 3. Send with Gmail

On the Google Account that should receive the digest:

1. Turn on **2-Step Verification**. It is free.
2. Open [App Passwords](https://myaccount.google.com/apppasswords).
3. Create one named `opportunity-bot`. Google shows 16 letters. Put them in `.env` as `GMAIL_APP_PASSWORD`. This is not your normal Gmail password.
4. Set `GMAIL_ADDRESS` to that same Gmail address. Leave `MAIL_TO` empty to send the digest to yourself.

Set `DRY_RUN=false` only after a saved row matches its page. The next command sends one email:

```powershell
.\.venv\Scripts\python.exe -m app.cli --slot morning
```

## 4. Linux server

The schedule is 09:00, 15:00, and 21:00 IST. Push this folder to GitHub first. The server clone does not include `.env`.

On the server:

```bash
sudo mkdir -p /opt/hackradar
sudo chown "$USER" /opt/hackradar
git clone https://github.com/Vi-shub/HackRadar.git /opt/hackradar
cd /opt/hackradar
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Copy `.env` from this PC to the server. Do not commit it.

```powershell
scp .env USER@SERVER:/opt/hackradar/.env
```

On the server, set `DRY_RUN=false` in that file, then:

```bash
chmod 600 /opt/hackradar/.env
cd /opt/hackradar
.venv/bin/python -m app.cli --check
crontab deploy/crontab.example
crontab -l
```

`crontab -l` should show `30 3`, `30 9`, and `30 15`. Those are UTC and equal 09:00, 15:00, and 21:00 IST. Ubuntu cron ignores `CRON_TZ` and follows the server clock, which is UTC. Each run needs outbound HTTPS and writes to `/opt/hackradar/output/send.log`.

To stop the emails, set `DRY_RUN=true` or run `crontab -r`.

## Failure notes

- Missing `GEMINI_API_KEY`: the key is still the placeholder. Run `--check`.
- All Tavily searches failed: the Tavily key is wrong or the account is out of credit. The run stops instead of sending an empty digest.
- Gemini `429`: the free-tier minute or daily cap was hit. The bot retries three times, then skips that page.
- Gmail `535`: the app password is wrong, or 2-Step Verification is off. Create a new app password. Do not use your normal Gmail password.
