# Utilities Suite

A desktop Python (`tkinter`) productivity suite backed by SQLite, providing user authentication, URL shortening, Email/SMS messaging, and customizable fake data generation.

## Features

- **Authentication**: Salted `PBKDF2-HMAC-SHA256` user registration and login stored in SQLite (`utilities_app.db`), with logout and re-login lifecycle support.
- **URL Shortener**: Shortens links via the TinyURL API, copies shortened links to the clipboard, and persists per-user URL history with double-click detail modals.
- **Email & SMS Sender**: Sends emails via Gmail SMTP SSL and SMS via the TextBee Android Gateway API asynchronously, logging recipient, subject, message body, delivery status, and local timestamps in SQLite.
- **Fake Data Generator**: Generates 10–100 customizable mock profiles using `Faker`, saves batches to SQLite, supports double-click detail modals, JSON row copy, and CSV/JSON export for both generated batches and saved history.

## Setup

1. **Create and activate a virtual environment** (from the `Utilities/` directory):

   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

2. **Install dependencies**:

   ```powershell
   pip install -r requirements.txt
   ```

3. **Configure environment variables** (required only for the Email & SMS Sender):

   ```powershell
   Copy-Item .env.example .env
   ```

   Edit `.env` and fill in your `SMTP_EMAIL`, `SMTP_APP_PASSWORD`, `TEXTBEE_API_KEY`, and `TEXTBEE_DEVICE_ID`.

## Running the Application

From inside the `Utilities/` directory (with your virtual environment activated):

```powershell
python main.py
```

On startup, `main.py` automatically initializes the local SQLite database (`utilities_app.db`) from `app/database/schema.sql` if it does not already exist.
