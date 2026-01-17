#!/usr/bin/env python3
"""
AutoRover Local Image Analyzer
==============================
Analyzes images from your phone using Claude Vision AI.
Generates observational descriptions for punch list items.

Usage:
    python analyze.py                    # Analyze all pending images
    python analyze.py --image photo.jpg  # Analyze single image
    python analyze.py --help

Setup:
    pip install anthropic python-dotenv
    cp config.env .env
    # Add your ANTHROPIC_API_KEY to .env
"""

import os
import sys
import json
import shutil
import base64
import argparse
from pathlib import Path
from datetime import datetime

# Load environment
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent / ".env")
load_dotenv(Path(__file__).parent / "config.env")

# Configuration
BASE_DIR = Path(__file__).parent
IMAGES_PENDING = BASE_DIR / "images" / "pending"
IMAGES_ANALYZED = BASE_DIR / "images" / "analyzed"
REPORTS_DIR = BASE_DIR / "reports"
LOGS_DIR = BASE_DIR / "logs"

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")

# Ensure directories exist
for d in [IMAGES_PENDING, IMAGES_ANALYZED, REPORTS_DIR, LOGS_DIR]:
    d.mkdir(parents=True, exist_ok=True)


def log(message):
    """Print timestamped log message"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] {message}")

    # Also write to log file
    log_file = LOGS_DIR / f"{datetime.now().strftime('%Y-%m-%d')}.log"
    with open(log_file, "a") as f:
        f.write(f"[{timestamp}] {message}\n")


def get_pending_images():
    """Get list of images waiting to be analyzed"""
    extensions = {'.jpg', '.jpeg', '.png', '.heic', '.heif'}
    images = []
    for f in IMAGES_PENDING.iterdir():
        if f.suffix.lower() in extensions:
            images.append(f)
    return sorted(images)


def analyze_image(image_path):
    """Analyze image using Claude Vision AI"""
    if not ANTHROPIC_API_KEY:
        log("ERROR: ANTHROPIC_API_KEY not set")
        return None

    from anthropic import Anthropic
    client = Anthropic(api_key=ANTHROPIC_API_KEY)

    # Read and encode image
    with open(image_path, "rb") as f:
        image_data = f.read()

    image_base64 = base64.standard_b64encode(image_data).decode("utf-8")

    # Determine media type
    suffix = image_path.suffix.lower()
    media_type = {
        '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg',
        '.png': 'image/png',
        '.heic': 'image/heic',
        '.heif': 'image/heif'
    }.get(suffix, 'image/jpeg')

    # Analysis prompt
    prompt = """Analyze this image for a property punch list inspection.

IMPORTANT: Use OBSERVATIONAL language only - describe what you SEE, not what should be DONE.

CORRECT examples:
- "There are dishes in the sink"
- "The paint is peeling near the window"
- "There is a water stain on the ceiling"

INCORRECT examples (never use):
- "Wash the dishes"
- "Repaint the window area"
- "Fix the water damage"

Analyze the image and return ONLY this JSON:
{
  "description": "observational description of what you see",
  "location": "room type (kitchen, bathroom, bedroom, living room, hallway, exterior, etc.)",
  "category": "cleanliness|damage|maintenance|safety|cosmetic|other",
  "severity": "minor|moderate|major",
  "details": "additional observations or context"
}"""

    try:
        message = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1024,
            messages=[{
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
                    {"type": "text", "text": prompt}
                ],
            }],
        )

        response_text = message.content[0].text.strip()

        # Parse JSON from response
        if response_text.startswith("{"):
            return json.loads(response_text)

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


def process_images():
    """Process all pending images"""
    images = get_pending_images()

    if not images:
        log("No pending images found in images/pending/")
        log("Transfer photos from your phone to: ~/vid analysis/images/pending/")
        return None

    log(f"Found {len(images)} image(s) to analyze")

    # Create report
    report = {
        "report_id": datetime.now().strftime("%Y-%m-%d-%H%M%S"),
        "generated_at": datetime.now().isoformat(),
        "project": os.environ.get("PROCORE_PROJECT_NAME", "Clean Apartment"),
        "project_id": os.environ.get("PROCORE_PROJECT_ID", "598134326440495"),
        "total_items": 0,
        "items": []
    }

    for i, image_path in enumerate(images, 1):
        log(f"[{i}/{len(images)}] Analyzing: {image_path.name}")

        analysis = analyze_image(image_path)

        if analysis:
            item = {
                "id": f"item-{i:03d}",
                "image": image_path.name,
                "image_path": str(IMAGES_ANALYZED / image_path.name),
                "description": analysis.get("description", ""),
                "location": analysis.get("location", "unknown"),
                "category": analysis.get("category", "other"),
                "severity": analysis.get("severity", "minor"),
                "details": analysis.get("details", ""),
                "analyzed_at": datetime.now().isoformat(),
                "procore_id": None,
                "synced": False
            }
            report["items"].append(item)
            report["total_items"] += 1

            log(f"    ✓ {analysis.get('description', '')[:60]}...")
            log(f"      Location: {analysis.get('location')} | Severity: {analysis.get('severity')}")

            # Move image to analyzed folder
            dest = IMAGES_ANALYZED / image_path.name
            shutil.move(str(image_path), str(dest))
            log(f"    → Moved to analyzed/")
        else:
            log(f"    ✗ Failed to analyze")

    # Save report
    report_file = REPORTS_DIR / f"{report['report_id']}_report.json"
    with open(report_file, "w") as f:
        json.dump(report, f, indent=2)

    log(f"\nReport saved: {report_file}")
    log(f"Total items analyzed: {report['total_items']}")

    # Also save as "latest" for easy access
    latest_file = REPORTS_DIR / "latest_report.json"
    with open(latest_file, "w") as f:
        json.dump(report, f, indent=2)

    return report


def analyze_single(image_path):
    """Analyze a single image"""
    path = Path(image_path)
    if not path.exists():
        log(f"ERROR: Image not found: {image_path}")
        return None

    log(f"Analyzing: {path.name}")
    analysis = analyze_image(path)

    if analysis:
        log(f"\n{'='*50}")
        log(f"ANALYSIS RESULT")
        log(f"{'='*50}")
        log(f"Description: {analysis.get('description')}")
        log(f"Location:    {analysis.get('location')}")
        log(f"Category:    {analysis.get('category')}")
        log(f"Severity:    {analysis.get('severity')}")
        log(f"Details:     {analysis.get('details')}")
        log(f"{'='*50}")

        print(json.dumps(analysis, indent=2))

    return analysis


def main():
    parser = argparse.ArgumentParser(
        description="AutoRover Local Image Analyzer",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python analyze.py                    # Analyze all pending images
  python analyze.py --image photo.jpg  # Analyze single image
  python analyze.py --list             # List pending images
        """
    )
    parser.add_argument("--image", "-i", help="Analyze single image file")
    parser.add_argument("--list", "-l", action="store_true", help="List pending images")

    args = parser.parse_args()

    log("=" * 50)
    log("AutoRover Local Image Analyzer")
    log("=" * 50)

    if args.list:
        images = get_pending_images()
        if images:
            log(f"Pending images ({len(images)}):")
            for img in images:
                log(f"  - {img.name}")
        else:
            log("No pending images")
        return

    if args.image:
        analyze_single(args.image)
    else:
        report = process_images()
        if report and report["total_items"] > 0:
            log(f"\nNext step: Run 'python push_to_procore.py' to sync to Procore")


if __name__ == "__main__":
    main()
