#!/usr/bin/env python3
"""
AutoRover Procore Sync
======================
Pushes analyzed punch list items to Procore.

Usage:
    python push_to_procore.py           # Push latest report to Procore
    python push_to_procore.py --auth    # Run OAuth authentication
    python push_to_procore.py --status  # Check Procore connection
    python push_to_procore.py --list    # List projects

Setup:
    pip install requests python-dotenv
"""

import os
import sys
import json
import webbrowser
import argparse
from pathlib import Path
from datetime import datetime
from urllib.parse import urlencode, parse_qs, urlparse
import requests

# Load environment
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent / ".env")
load_dotenv(Path(__file__).parent / "config.env")

# Configuration
BASE_DIR = Path(__file__).parent
REPORTS_DIR = BASE_DIR / "reports"
TOKENS_FILE = BASE_DIR / ".procore_tokens.json"

# Procore credentials
PROCORE_CLIENT_ID = os.environ.get("PROCORE_CLIENT_ID", "ppdoB40LEwk70acUUMBAo2_Lpns9PFWRQ6ncWV94RH0")
PROCORE_CLIENT_SECRET = os.environ.get("PROCORE_CLIENT_SECRET", "2TMYoUzHbrkZ6JSnZsW2kuTgWaWe2HY2AsSNbY8Lcsg")
PROCORE_REDIRECT_URI = os.environ.get("PROCORE_REDIRECT_URI", "https://autorover.com")
PROCORE_PROJECT_ID = os.environ.get("PROCORE_PROJECT_ID", "598134326440495")
PROCORE_COMPANY_ID = os.environ.get("PROCORE_COMPANY_ID", "598134325779836")

# API URLs
PROCORE_AUTH_URL = "https://login.procore.com/oauth/authorize"
PROCORE_TOKEN_URL = "https://login.procore.com/oauth/token"
PROCORE_API_BASE = "https://api.procore.com"


def log(message):
    """Print timestamped log message"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] {message}")


def save_tokens(tokens):
    """Save OAuth tokens to file"""
    with open(TOKENS_FILE, "w") as f:
        json.dump(tokens, f, indent=2)
    log(f"Tokens saved to {TOKENS_FILE}")


def load_tokens():
    """Load OAuth tokens from file"""
    if TOKENS_FILE.exists():
        with open(TOKENS_FILE) as f:
            return json.load(f)
    return None


def get_auth_url():
    """Generate OAuth authorization URL"""
    params = {
        "client_id": PROCORE_CLIENT_ID,
        "response_type": "code",
        "redirect_uri": PROCORE_REDIRECT_URI,
    }
    return f"{PROCORE_AUTH_URL}?{urlencode(params)}"


def exchange_code_for_token(code):
    """Exchange authorization code for access token"""
    data = {
        "grant_type": "authorization_code",
        "client_id": PROCORE_CLIENT_ID,
        "client_secret": PROCORE_CLIENT_SECRET,
        "code": code,
        "redirect_uri": PROCORE_REDIRECT_URI,
    }

    response = requests.post(PROCORE_TOKEN_URL, data=data)

    if response.status_code == 200:
        tokens = response.json()
        tokens["obtained_at"] = datetime.now().isoformat()
        save_tokens(tokens)
        return tokens
    else:
        log(f"ERROR: Token exchange failed: {response.text}")
        return None


def refresh_token(refresh_token):
    """Refresh access token"""
    data = {
        "grant_type": "refresh_token",
        "client_id": PROCORE_CLIENT_ID,
        "client_secret": PROCORE_CLIENT_SECRET,
        "refresh_token": refresh_token,
    }

    response = requests.post(PROCORE_TOKEN_URL, data=data)

    if response.status_code == 200:
        tokens = response.json()
        tokens["obtained_at"] = datetime.now().isoformat()
        save_tokens(tokens)
        return tokens
    else:
        log(f"ERROR: Token refresh failed: {response.text}")
        return None


def get_access_token():
    """Get valid access token, refreshing if needed"""
    tokens = load_tokens()

    if not tokens:
        log("No tokens found. Run: python push_to_procore.py --auth")
        return None

    # TODO: Check token expiration and refresh if needed
    # For now, just return the access token
    return tokens.get("access_token")


def procore_api(method, endpoint, data=None, files=None):
    """Make authenticated Procore API request"""
    access_token = get_access_token()
    if not access_token:
        return None

    headers = {
        "Authorization": f"Bearer {access_token}",
    }

    if data and not files:
        headers["Content-Type"] = "application/json"

    url = f"{PROCORE_API_BASE}{endpoint}"

    try:
        if method == "GET":
            response = requests.get(url, headers=headers, params=data)
        elif method == "POST":
            if files:
                response = requests.post(url, headers=headers, data=data, files=files)
            else:
                response = requests.post(url, headers=headers, json=data)
        elif method == "PATCH":
            response = requests.patch(url, headers=headers, json=data)
        else:
            log(f"Unknown method: {method}")
            return None

        if response.status_code in [200, 201]:
            return response.json()
        else:
            log(f"API Error {response.status_code}: {response.text[:500]}")
            return None

    except Exception as e:
        log(f"Request failed: {e}")
        return None


def run_oauth():
    """Run OAuth authentication flow"""
    log("Starting OAuth authentication...")

    auth_url = get_auth_url()
    log(f"\nOpening browser for authorization...")
    log(f"If browser doesn't open, visit:\n{auth_url}\n")

    webbrowser.open(auth_url)

    log("After authorizing, you'll be redirected to autorover.com")
    log("Copy the FULL URL from your browser's address bar and paste it here:")

    redirect_url = input("\nPaste redirect URL: ").strip()

    # Parse the code from the URL
    parsed = urlparse(redirect_url)
    params = parse_qs(parsed.query)

    if "code" in params:
        code = params["code"][0]
        log(f"Got authorization code: {code[:20]}...")

        tokens = exchange_code_for_token(code)
        if tokens:
            log("✓ Authentication successful!")
            log(f"Access token: {tokens.get('access_token', '')[:20]}...")
            return True
    else:
        log("ERROR: No authorization code found in URL")
        log("Make sure you copied the full URL including the ?code= parameter")

    return False


def check_status():
    """Check Procore connection status"""
    log("Checking Procore connection...")

    tokens = load_tokens()
    if not tokens:
        log("✗ Not authenticated. Run: python push_to_procore.py --auth")
        return False

    # Try to get user info
    result = procore_api("GET", "/rest/v1.0/me")
    if result:
        log(f"✓ Connected as: {result.get('name', 'Unknown')}")
        log(f"  Email: {result.get('login', 'Unknown')}")
        return True
    else:
        log("✗ Connection failed. Try re-authenticating.")
        return False


def list_projects():
    """List available Procore projects"""
    log("Fetching projects...")

    result = procore_api("GET", "/rest/v1.0/projects", {"company_id": PROCORE_COMPANY_ID})

    if result:
        log(f"\nFound {len(result)} project(s):")
        for project in result:
            log(f"  [{project.get('id')}] {project.get('name')}")
    else:
        log("Failed to fetch projects")


def create_punch_item(item, project_id):
    """Create a punch item in Procore"""
    data = {
        "punch_item": {
            "name": item.get("description", "Punch item")[:255],
            "description": f"{item.get('description', '')}\n\nLocation: {item.get('location', 'Unknown')}\nCategory: {item.get('category', 'Other')}\nSeverity: {item.get('severity', 'Minor')}\nDetails: {item.get('details', '')}",
            "status": "initiated",
            # "location_id": None,  # Would need to map locations
            # "assignee_id": None,  # Would need to assign
        }
    }

    result = procore_api("POST", f"/rest/v1.0/projects/{project_id}/punch_items", data)

    if result:
        return result.get("id")
    return None


def push_report(report_file=None):
    """Push report items to Procore"""
    # Load report
    if report_file:
        report_path = Path(report_file)
    else:
        report_path = REPORTS_DIR / "latest_report.json"

    if not report_path.exists():
        log(f"ERROR: Report not found: {report_path}")
        log("Run 'python analyze.py' first to generate a report")
        return False

    with open(report_path) as f:
        report = json.load(f)

    log(f"Loaded report: {report.get('report_id')}")
    log(f"Items to sync: {report.get('total_items', 0)}")

    project_id = report.get("project_id", PROCORE_PROJECT_ID)

    synced = 0
    failed = 0

    for item in report.get("items", []):
        if item.get("synced"):
            log(f"  Skipping (already synced): {item.get('id')}")
            continue

        log(f"  Syncing: {item.get('description', '')[:50]}...")

        procore_id = create_punch_item(item, project_id)

        if procore_id:
            item["procore_id"] = procore_id
            item["synced"] = True
            item["synced_at"] = datetime.now().isoformat()
            synced += 1
            log(f"    ✓ Created punch item #{procore_id}")
        else:
            failed += 1
            log(f"    ✗ Failed to create")

    # Update report with sync status
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)

    log(f"\nSync complete: {synced} succeeded, {failed} failed")
    return synced > 0


def main():
    parser = argparse.ArgumentParser(
        description="AutoRover Procore Sync",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python push_to_procore.py           # Push latest report
  python push_to_procore.py --auth    # Authenticate with Procore
  python push_to_procore.py --status  # Check connection
  python push_to_procore.py --list    # List projects
        """
    )
    parser.add_argument("--auth", action="store_true", help="Run OAuth authentication")
    parser.add_argument("--status", action="store_true", help="Check Procore connection")
    parser.add_argument("--list", action="store_true", help="List Procore projects")
    parser.add_argument("--report", "-r", help="Specific report file to push")

    args = parser.parse_args()

    log("=" * 50)
    log("AutoRover Procore Sync")
    log("=" * 50)

    if args.auth:
        run_oauth()
    elif args.status:
        check_status()
    elif args.list:
        list_projects()
    else:
        # Check connection first
        if not check_status():
            log("\nRun: python push_to_procore.py --auth")
            return

        push_report(args.report)


if __name__ == "__main__":
    main()
