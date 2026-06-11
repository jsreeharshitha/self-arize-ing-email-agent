import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv(override=True)

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
VOYAGE_API_KEY = os.getenv("VOYAGE_API_KEY")
PHOENIX_API_KEY = os.getenv("PHOENIX_API_KEY")
PHOENIX_PROJECT_NAME = os.getenv("PHOENIX_PROJECT_NAME", "gmail-suite-sam")
PHOENIX_COLLECTOR_ENDPOINT = os.getenv("PHOENIX_COLLECTOR_ENDPOINT", "https://app.phoenix.arize.com")

DB_NAME = "smart_email_manager"
PREFERENCES_COLLECTION = "UserPreferences"
SESSIONS_COLLECTION = "UserSessions"
EMAIL_COLLECTION = "EmailData"
