import os
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
SLACK_WEBHOOK_URL = os.getenv("https://hooks.slack.com/services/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")