import json
import os
from datetime import datetime, timedelta

from dotenv import load_dotenv
load_dotenv()

from google import genai
from google.genai import types

from SlackApi import send_slack
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

from provisioning_db import PROVISIONING_DB


# ---------------------------
# ENV SAFETY
# ---------------------------
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
SLACK_BOT_TOKEN = os.getenv("SLACK_BOT_TOKEN")

if not GEMINI_API_KEY:
    raise Exception("GEMINI_API_KEY is missing")

if not SLACK_BOT_TOKEN:
    raise Exception("SLACK_BOT_TOKEN is missing")


# ---------------------------
# CLIENTS
# ---------------------------
client = genai.Client(
    api_key=GEMINI_API_KEY,
    http_options={"api_version": "v1beta"}
)

slack_client = WebClient(token=SLACK_BOT_TOKEN)


# ---------------------------
# DEADLINE
# ---------------------------
def get_doha_deadline(start_date_str):
    try:
        start_dt = datetime.strptime(start_date_str, "%Y-%m-%d")
        deadline_dt = start_dt - timedelta(days=1)
        return f"{deadline_dt.strftime('%Y-%m-%d')} at 17:00 Doha Time (UTC+3)"
    except Exception:
        return "17:00 Doha Time (UTC+3) day before start"


# ---------------------------
# SLACK CHECK
# ---------------------------
def check_fellow_channel(fellow_name: str) -> bool:
    channel_name = f"fellows-{fellow_name.lower()}"

    try:
        cursor = None

        while True:
            response = slack_client.conversations_list(cursor=cursor)

            for channel in response.get("channels", []):
                if channel.get("name") == channel_name:
                    return True

            cursor = response.get("response_metadata", {}).get("next_cursor")
            if not cursor:
                break

        return False

    except SlackApiError:
        return False


# ---------------------------
# CLAUDE CHECK (internal DB)
# ---------------------------
def check_claude_workspace(fellow_name: str) -> bool:
    record = PROVISIONING_DB.get(fellow_name.lower())
    return bool(record and record.get("claude_workspace"))


# ---------------------------
# MAIN AGENT
# ---------------------------
def run_onboarding_agent(fellow_name: str, start_date: str):

    deadline = get_doha_deadline(start_date)

    slack_exists = check_fellow_channel(fellow_name)
    claude_exists = check_claude_workspace(fellow_name)

    onboarding_schema = types.Schema(
        type=types.Type.OBJECT,
        properties={
            "fellow": types.Schema(type=types.Type.STRING),

            "status": types.Schema(
                type=types.Type.STRING,
                enum=["green", "amber", "red"]
            ),

            "deadline": types.Schema(type=types.Type.STRING),

            "tech_provisioning": types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "slack_channels": types.Schema(
                        type=types.Type.ARRAY,
                        items=types.Schema(type=types.Type.STRING)
                    ),
                    "claude_ai": types.Schema(type=types.Type.STRING),
                    "google_drive_template": types.Schema(type=types.Type.STRING),
                }
            ),

            "linear_tasks": types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "setup_and_tech": types.Schema(
                        type=types.Type.ARRAY,
                        items=types.Schema(type=types.Type.STRING)
                    ),
                    "meet_the_team": types.Schema(
                        type=types.Type.ARRAY,
                        items=types.Schema(type=types.Type.STRING)
                    ),
                    "market_gauge": types.Schema(
                        type=types.Type.ARRAY,
                        items=types.Schema(type=types.Type.STRING)
                    ),
                }
            ),

            "slack_nudge": types.Schema(type=types.Type.STRING),

            "workspace_status": types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "slack_channel_exists": types.Schema(type=types.Type.BOOLEAN),
                    "claude_workspace_provisioned": types.Schema(type=types.Type.BOOLEAN),
                }
            ),
        },

        required=[
            "fellow",
            "status",
            "deadline",
            "tech_provisioning",
            "linear_tasks",
            "slack_nudge",
            "workspace_status"
        ]
    )

    prompt = f"""
    Fellow: {fellow_name}
    Start: {start_date}
    Deadline: {deadline}

    Slack exists: {slack_exists}
    Claude exists: {claude_exists}

    Create onboarding plan with:
    - 15 tasks total
    - 3 categories (5 each)
    """

    try:
        response = client.models.generate_content(
            model="gemini-2.0-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=onboarding_schema,
                temperature=0.1,
            ),
        )

        data = json.loads(response.text)

    except Exception:
        data = {
            "fellow": fellow_name,
            "status": "amber",
            "deadline": deadline,

            "tech_provisioning": {
                "slack_channels": ["#welcome", "#general", "#fellows"],
                "claude_ai": "Provisioned" if claude_exists else "Not provisioned",
                "google_drive_template": "Pending creation"
            },

            "linear_tasks": {
                "setup_and_tech": [],
                "meet_the_team": [],
                "market_gauge": []
            },

            "slack_nudge": "Fallback plan generated.",

            "workspace_status": {
                "slack_channel_exists": slack_exists,
                "claude_workspace_provisioned": claude_exists
            }
        }

    status_icons = {"green": "🟢", "amber": "🟡", "red": "🔴"}
    icon = status_icons.get(data.get("status"), "⚪")

    message = (
        f"{icon} *TECH ONBOARDING STATUS*\n\n"
        f"👤 Fellow: {fellow_name}\n"
        f"📅 Start: {start_date}\n"
        f"⏰ Deadline: {deadline}\n\n"
        f"📡 Slack: {slack_exists}\n"
        f"🤖 Claude: {claude_exists}\n\n"
        f"💡 {data.get('slack_nudge')}"
    )

    send_slack(message)

    return data