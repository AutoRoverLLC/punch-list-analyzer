#!/usr/bin/env python3
"""
AutoRover AI Image Analyzer
===========================
Fetches pending images from autorover.com, runs Claude Vision AI analysis,
and pushes observational descriptions back to the API.

Usage:
    python ai_analyzer.py              # Process all pending images
    python ai_analyzer.py --once       # Process one image and exit
    python ai_analyzer.py --watch      # Continuously watch for new images

Requirements:
    pip install anthropic requests python-dotenv
"""

import os
import sys
import json
import time
import base64
import argparse
import requests
from pathlib import Path
from datetime import datetime

# Load environment variables
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent / "config.env")

# Configuration
AUTOROVER_API = os.environ.get("AUTOROVER_API_URL", "https://autorover.com/api")
ADMIN_API_KEY = os.environ.get("ADMIN_API_KEY")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")

# Validate configuration
if not ADMIN_API_KEY:
    print("ERROR: ADMIN_API_KEY not set in environment")
    sys.exit(1)
if not ANTHROPIC_API_KEY:
    print("ERROR: ANTHROPIC_API_KEY not set in environment")
    sys.exit(1)

# Initialize Anthropic client
from anthropic import Anthropic
client = Anthropic(api_key=ANTHROPIC_API_KEY)

# Headers for API requests
HEADERS = {
    "X-Admin-Key": ADMIN_API_KEY,
    "Content-Type": "application/json"
}


def log(message):
    """Print timestamped log message"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] {message}")


def fetch_pending_images():
    """Fetch images awaiting AI analysis"""
    try:
        response = requests.get(
            f"{AUTOROVER_API}/admin/images",
            params={"status": "pending"},
            headers=HEADERS,
            timeout=30
        )
        response.raise_for_status()
        data = response.json()
        return data.get("data", [])
    except requests.RequestException as e:
        log(f"ERROR fetching images: {e}")
        return []


def download_image(image_id):
    """Download image file for analysis"""
    try:
        response = requests.get(
            f"{AUTOROVER_API}/admin/images/{image_id}/download",
            headers=HEADERS,
            timeout=60
        )
        response.raise_for_status()
        return response.content
    except requests.RequestException as e:
        log(f"ERROR downloading image {image_id}: {e}")
        return None


def analyze_image(image_data, filename="image.jpg"):
    """Use Claude Vision to analyze the image"""
    # Determine media type
    media_type = "image/jpeg"
    if filename.lower().endswith(".png"):
        media_type = "image/png"
    elif filename.lower().endswith(".heic"):
        media_type = "image/heic"

    # Encode image
    image_base64 = base64.standard_b64encode(image_data).decode("utf-8")

    # Analysis prompt - emphasizes OBSERVATIONAL language
    prompt = """Analyze this image of a property/apartment for a punch list inspection.

Your task is to provide an OBSERVATIONAL description - describe what you SEE, not what should be DONE.

CORRECT (Observational):
- "There are dishes in the sink"
- "There are cans on the counter"
- "The paint is peeling near the window"
- "There is a water stain on the ceiling"

INCORRECT (Demanding/Commanding):
- "Wash the dishes in the sink"
- "Put the cans away"
- "Repaint the area near the window"
- "Fix the water damage on the ceiling"

Analyze the image and return a JSON object with:
{
  "description": "observational description of what you see",
  "location": "estimated location (kitchen, bathroom, bedroom, living room, etc.)",
  "category": "cleanliness|damage|maintenance|safety|other",
  "severity": "minor|moderate|major",
  "details": "any additional observations"
}

Return ONLY the JSON object, no other text."""

    try:
        message = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1024,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": media_type,
                                "data": image_base64,
                            },
                        },
                        {
                            "type": "text",
                            "text": prompt
                        }
                    ],
                }
            ],
        )

        # Parse response
        response_text = message.content[0].text.strip()

        # Try to extract JSON from response
        if response_text.startswith("{"):
            return json.loads(response_text)
        else:
            # Try to find JSON in response
            import re
            json_match = re.search(r'\{[^{}]+\}', response_text, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())

        # Fallback
        return {
            "description": response_text[:500],
            "location": "unknown",
            "category": "other",
            "severity": "minor",
            "details": ""
        }

    except Exception as e:
        log(f"ERROR analyzing image: {e}")
        return None


def push_results(item_id, analysis):
    """Push AI analysis results back to AutoRover"""
    try:
        payload = {
            "description": analysis["description"],
            "location": analysis.get("location", "unknown"),
            "status": "analyzed",
            "metadata": {
                "category": analysis.get("category", "other"),
                "severity": analysis.get("severity", "minor"),
                "details": analysis.get("details", ""),
                "analyzed_at": datetime.now().isoformat(),
                "analyzer": "claude-sonnet-4"
            }
        }

        response = requests.put(
            f"{AUTOROVER_API}/admin/punch-items/{item_id}",
            headers=HEADERS,
            json=payload,
            timeout=30
        )
        response.raise_for_status()
        return response.json()

    except requests.RequestException as e:
        log(f"ERROR pushing results for {item_id}: {e}")
        return None


def process_images(limit=None):
    """Process pending images"""
    log("Fetching pending images...")
    images = fetch_pending_images()

    if not images:
        log("No pending images found")
        return 0

    log(f"Found {len(images)} pending image(s)")

    if limit:
        images = images[:limit]

    processed = 0
    for image in images:
        image_id = image.get("id")
        filename = image.get("filename", "image.jpg")

        log(f"Processing: {image_id} ({filename})")

        # Download
        log(f"  Downloading...")
        image_data = download_image(image_id)
        if not image_data:
            log(f"  FAILED to download, skipping")
            continue

        # Analyze
        log(f"  Analyzing with Claude Vision...")
        analysis = analyze_image(image_data, filename)
        if not analysis:
            log(f"  FAILED to analyze, skipping")
            continue

        log(f"  Description: {analysis['description'][:80]}...")
        log(f"  Location: {analysis.get('location', 'unknown')}")
        log(f"  Severity: {analysis.get('severity', 'unknown')}")

        # Push results
        log(f"  Pushing results...")
        result = push_results(image_id, analysis)
        if result:
            log(f"  SUCCESS: {result.get('message', 'Updated')}")
            processed += 1
        else:
            log(f"  FAILED to push results")

    return processed


def watch_mode(interval=30):
    """Continuously watch for new images"""
    log(f"Starting watch mode (checking every {interval}s)")
    log("Press Ctrl+C to stop")

    while True:
        try:
            processed = process_images()
            if processed > 0:
                log(f"Processed {processed} image(s)")
            time.sleep(interval)
        except KeyboardInterrupt:
            log("Watch mode stopped")
            break


def main():
    parser = argparse.ArgumentParser(description="AutoRover AI Image Analyzer")
    parser.add_argument("--once", action="store_true", help="Process one image and exit")
    parser.add_argument("--watch", action="store_true", help="Continuously watch for new images")
    parser.add_argument("--interval", type=int, default=30, help="Watch interval in seconds")

    args = parser.parse_args()

    log("=" * 50)
    log("AutoRover AI Image Analyzer")
    log("=" * 50)
    log(f"API: {AUTOROVER_API}")

    if args.watch:
        watch_mode(args.interval)
    elif args.once:
        process_images(limit=1)
    else:
        processed = process_images()
        log(f"Done! Processed {processed} image(s)")


if __name__ == "__main__":
    main()
