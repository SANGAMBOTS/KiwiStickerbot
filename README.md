# 🎨 Telegram Sticker Maker Bot

A powerful Telegram Sticker Maker Bot built with **Pyrogram** and **Pillow**.

Create high-quality Telegram stickers directly from photos, images, or text with automatic background removal, resizing, and optimization.

---

## ✨ Features

- 🖼️ Create static Telegram stickers
- 🎭 PNG image support
- 📝 Text to Sticker
- 🎨 Custom fonts
- ⚡ Fast processing
- 🤖 Built with Pyrogram v2
- 💾 MongoDB Support
- 🔒 Owner/Admin System
- 📦 Easy Deployment
- 🌐 Works on Windows, Linux & VPS

---

# 📂 Project Structure

```text
stickermaker/
│
├── bot.py
├── config.py
├── requirements.txt
├── .env
├── handlers/
├── utils/
├── fonts/
├── assets/
├── database/
└── README.md
```

---

# 🚀 Installation

## Clone Repository

```bash
git clone https://github.com/itachiplub-cloud/stickerbot.git

cd stickerbot
```

---

## Create Virtual Environment

### Windows

```bash
python -m venv .venv

.venv\Scripts\activate
```

### Linux / Ubuntu / WSL

```bash
python3 -m venv .venv

source .venv/bin/activate
```

---

## Install Requirements

```bash
pip install -r requirements.txt
```

---

# ⚙ Environment Variables

Copy `.env.example` to `.env`:

```bash
# Windows
copy .env.example .env

# Linux / macOS
cp .env.example .env
```

Open `.env` and fill in your credentials:

```env
API_ID=12345678
API_HASH=your_telegram_api_hash_here
BOT_TOKEN=your_bot_token_here
MONGODB_URI=mongodb://localhost:27017
ADMIN_USER_ID=123456789
```

### Environment Variable Reference

| Variable | Required | Description | Default |
|---|---|---|---|
| `API_ID` | Yes | Telegram API ID from [my.telegram.org](https://my.telegram.org) | - |
| `API_HASH` | Yes | Telegram API Hash from [my.telegram.org](https://my.telegram.org) | - |
| `BOT_TOKEN` | Yes | Telegram Bot Token from [@BotFather](https://t.me/BotFather) | - |
| `ADMIN_USER_ID` | Yes | Numeric Telegram user ID of the admin/owner (comma-separated for multiple) | - |
| `MONGODB_URI` | Yes | MongoDB connection URI (`mongodb://...` or `mongodb+srv://...`) | - |
| `DB_NAME` | No | Database name in MongoDB | `sticker_bot` |
| `COLLECTION_NAME` | No | Collection name for user data | `users` |
| `PACKS_COLLECTION_NAME` | No | Collection name for sticker packs | `sticker_packs` |
| `DEFAULT_EMOJI` | No | Default sticker emoji | `✨` |
| `TEMP_DIR` | No | Directory for temporary files | `temp_stickers` |
| `FORCE_SUB_CHANNELS` | No | Comma-separated channels required for force-sub (e.g. `@channel`) | - |
| `CUSTOM_FONT_PATH` | No | Path to custom `.ttf` font file | - |

---

# ▶ Run Bot

Windows

```bash
python bot.py
```

Linux

```bash
python3 bot.py
```

---

# 📦 Install FFmpeg (Optional)

Ubuntu

```bash
sudo apt update
sudo apt install ffmpeg
```

Windows

Download FFmpeg

https://ffmpeg.org/download.html

---

# 🛠 Commands

| Command | Description |
|----------|-------------|
| /start | Start Bot |
| /help | Help Menu |
| /sticker | Create Sticker |
| /text | Text to Sticker |

---

# 📋 Requirements

- Python 3.11+
- MongoDB
- Pillow
- Pyrogram v2
- TgCrypto

---

# Install Dependencies

```bash
pip install -r requirements.txt
```

---

# ❤️ Support

If you like this project don't forget to ⭐ the repository.

---

# 👨‍💻 Developer

**GitHub**

https://github.com/itachiplub-cloud

---

# 📜 License

MIT License

## Bot health and UptimeRobot

Run one web service with `python stick.py`. Do not run a second worker with the same Telegram session. Set credentials in the hosting dashboard. The container excludes local environment and Telegram session files.

Use the platform's `PORT` and enable a public HTTPS domain. Railway checks `/health` during deployment. For Render, set Health Check Path to `/health`. Without `PORT`, local runs listen on `http://127.0.0.1:8080/health`.

In UptimeRobot add an HTTP(s) monitor for `https://YOUR-BOT-DOMAIN/health` with a five-minute interval. GET and HEAD work at both `/health` and `/`. A ready Pyrogram session returns 200. A disconnected session returns 503. The endpoint starts after bot initialization, so startup or a stalled bot loop can cause a timeout. It does not send test messages or check MongoDB. Monitoring does not guarantee that the host will stay awake.

### Render Web Service

For a new Blueprint, connect the bot repository and select its root `render.yaml`. Enter the five requested environment values in Render. If you create a Web Service manually, select Docker, leave Root Directory empty when the Dockerfile is at the repository root, leave Docker Command blank and set Health Check Path to `/health`. Render supplies PORT. Use your existing database and collection names if you changed the defaults. Set OWNER_ID separately if the owner differs from the first admin.

For UptimeRobot, copy the public Render service URL and append `/health`. Free services can spin down. A sleeping Telegram bot cannot receive updates to wake itself. Use an always-on instance if uninterrupted operation is essential.
