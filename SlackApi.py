import requests
import os
from config import SLACK_WEBHOOK_URL # Try to use the config import first

def send_slack(message: str):
    # FALLBACK: If config fails, we use the hardcoded URL as a safety net
    url = SLACK_WEBHOOK_URL or "https://hooks.slack.com/services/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"
    
    payload = {"text": message}
    
    try:
        # Tech best practice: Set a timeout so your app doesn't hang if Slack is down
        response = requests.post(url, json=payload, timeout=10)
        
        # Raise an error for 4xx or 5xx status codes
        response.raise_for_status() 
        
        print(f"INFO: Slack notification sent successfully (Status: {response.status_code})")
        return response.status_code
        
    except requests.exceptions.RequestException as e:
        # Log the specific error for technical debugging
        print(f"ERROR: Slack Integration failed: {e}")
        return 500