# Single service: the web process also runs the Telegram bot and the daily
# bhavcopy ingest scheduler (both started in app/main.py's FastAPI lifespan).
web: uvicorn app.main:app --host 0.0.0.0 --port $PORT
