from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    telegram_bot_token: str
    anthropic_api_key: str
    gemini_api_key: str


    # LLM model selection — change these to swap providers without touching code.
    # See app/llm.py for all valid aliases.
    analysis_model: str = "CLAUDE_HAIKU_4_5"
    translation_model: str = "GEMINI2_5"


    razorpay_key_id: str
    razorpay_key_secret: str

    webhook_base_url: str = ""
    database_url: str = "sqlite+aiosqlite:///./stockbot.db"

    # In-process daily bhavcopy ingest (one Railway service, no separate cron).
    enable_scheduler: bool = True
    scheduler_hour_ist: int = 20   # run after NSE publishes the day's bhavcopy

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()

# ── Tier definitions ──────────────────────────────────────────────────────────

TIER_PRICES: dict[str, int] = {
    "full":        4900,   # ₹49
    "deep":        9900,   # ₹99
    "fundamental": 7900,   # ₹79
    "kyc":         4900,   # ₹49
}

TIER_LABELS: dict[str, str] = {
    "full":        "₹49",
    "deep":        "₹99",
    "fundamental": "₹79",
    "kyc":         "₹49",
}

VALID_TIERS: frozenset[str] = frozenset(TIER_PRICES)

# ── Language support ──────────────────────────────────────────────────────────
# Maps user-facing keyword → display name used in prompts and UI

SUPPORTED_LANGUAGES: dict[str, str] = {
    "hindi":     "Hindi",
    "tamil":     "Tamil",
    "telugu":    "Telugu",
    "kannada":   "Kannada",
    "malayalam": "Malayalam",
    "marathi":   "Marathi",
    "gujarati":  "Gujarati",
    "bengali":   "Bengali",
    "punjabi":   "Punjabi",
    "odia":      "Odia",
}

# ── Company name lookup (used for news search) ────────────────────────────────

COMPANY_NAMES: dict[str, str] = {
    "RELIANCE":   "Reliance Industries",
    "TCS":        "Tata Consultancy Services",
    "INFY":       "Infosys",
    "HDFCBANK":   "HDFC Bank",
    "ICICIBANK":  "ICICI Bank",
    "SBIN":       "State Bank of India",
    "HINDUNILVR": "Hindustan Unilever",
    "BHARTIARTL": "Bharti Airtel",
    "WIPRO":      "Wipro",
    "AXISBANK":   "Axis Bank",
    "BAJFINANCE": "Bajaj Finance",
    "KOTAKBANK":  "Kotak Mahindra Bank",
    "LT":         "Larsen and Toubro",
    "ASIANPAINT": "Asian Paints",
    "TATAMOTORS": "Tata Motors",
    "TATASTEEL":  "Tata Steel",
    "MARUTI":     "Maruti Suzuki",
    "SUNPHARMA":  "Sun Pharmaceutical",
    "ONGC":       "Oil and Natural Gas Corporation",
    "POWERGRID":  "Power Grid Corporation",
    "HAL":        "Hindustan Aeronautics Limited",
    "NTPC":       "NTPC Limited",
    "ADANIENT":   "Adani Enterprises",
    "ADANIPORTS": "Adani Ports",
    "ULTRACEMCO": "UltraTech Cement",
    "TITAN":      "Titan Company",
    "NESTLEIND":  "Nestle India",
    "ITC":        "ITC Limited",
    "M&M":        "Mahindra and Mahindra",
    "BAJAJFINSV": "Bajaj Finserv",
}
