from dotenv import load_dotenv
import os

load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GOOGLE_PLACES_API_KEY = os.getenv("GOOGLE_PLACES_API_KEY")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")

# Pune location bias (city center)
PUNE_LAT = 18.5204
PUNE_LNG = 73.8567
SEARCH_RADIUS_METERS = 5000.0

# Quality floor
MIN_RATING = 3.8
MAX_RESULTS = 10

# Validate all keys are present on startup
missing = [k for k, v in {
    "TELEGRAM_BOT_TOKEN": TELEGRAM_BOT_TOKEN,
    "GOOGLE_PLACES_API_KEY": GOOGLE_PLACES_API_KEY,
    "ANTHROPIC_API_KEY": ANTHROPIC_API_KEY
}.items() if not v]

if missing:
    raise ValueError(f"Missing keys in .env: {missing}")
