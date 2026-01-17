#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AutoRover Local Punch List Analyzer
====================================
Local web UI for construction defect analysis.
Images are analyzed by Claude Code (in your terminal session) on request.

Usage:
    python app.py
    # Then open http://localhost:5000
    # Upload images, then ask Claude Code to analyze them

Requirements:
    pip install flask python-dotenv
"""

import os
import json
import uuid
from pathlib import Path
from datetime import datetime
from flask import Flask, render_template, request, jsonify, send_from_directory

# Load environment
from dotenv import load_dotenv
env_path = Path(__file__).parent.parent / ".env"
config_path = Path(__file__).parent.parent / "config.env"
load_dotenv(env_path)
load_dotenv(config_path)

# Configuration
BASE_DIR = Path(__file__).parent
UPLOADS_DIR = BASE_DIR / "uploads"
ANALYSIS_FILE = BASE_DIR / "analysis.json"
REPORTS_DIR = Path(__file__).parent.parent / "reports"

UPLOADS_DIR.mkdir(exist_ok=True)
REPORTS_DIR.mkdir(exist_ok=True)

# Initialize Flask
app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 100MB max upload


def load_analysis():
    """Load analysis data from JSON file"""
    if ANALYSIS_FILE.exists():
        with open(ANALYSIS_FILE) as f:
            return json.load(f)
    return {"items": []}


def save_analysis(data):
    """Save analysis data to JSON file"""
    with open(ANALYSIS_FILE, "w") as f:
        json.dump(data, f, indent=2)


def get_pending_images():
    """Get list of images awaiting analysis"""
    data = load_analysis()
    return [item for item in data["items"] if item["status"] == "awaiting_analysis"]


@app.route('/')
def index():
    """Main page"""
    return render_template('index.html')


@app.route('/upload', methods=['POST'])
def upload_images():
    """Handle image uploads and start automatic analysis"""
    if 'images' not in request.files:
        return jsonify({"error": "No images provided"}), 400

    files = request.files.getlist('images')
    data = load_analysis()
    results = []

    for file in files:
        if file.filename == '':
            continue

        # Generate unique filename
        ext = Path(file.filename).suffix.lower()
        if ext not in ['.jpg', '.jpeg', '.png', '.heic', '.heif', '.webp', '.gif']:
            continue

        item_id = str(uuid.uuid4())[:8]
        filename = f"{item_id}{ext}"
        filepath = UPLOADS_DIR / filename

        # Save file
        file.save(filepath)

        item = {
            "id": item_id,
            "filename": filename,
            "original_name": file.filename,
            "filepath": str(filepath),
            "uploaded_at": datetime.now().isoformat(),
            "analysis": None,
            "status": "awaiting_analysis"
        }

        data["items"].append(item)
        results.append(item)

    save_analysis(data)

    return jsonify({
        "success": True,
        "count": len(results),
        "items": results,
        "message": f"Uploaded {len(results)} image(s). Ask Claude Code to analyze them!"
    })


@app.route('/items', methods=['GET'])
def get_items():
    """Get all items"""
    data = load_analysis()
    items = data.get("items", [])

    return jsonify({
        "items": items,
        "stats": {
            "total": len(items),
            "awaiting_analysis": len([i for i in items if i["status"] == "awaiting_analysis"]),
            "pending_review": len([i for i in items if i["status"] == "pending_review"]),
            "approved": len([i for i in items if i["status"] == "approved"]),
            "rejected": len([i for i in items if i["status"] == "rejected"])
        }
    })


@app.route('/items/<item_id>/approve', methods=['POST'])
def approve_item(item_id):
    """Approve a defect item"""
    data = load_analysis()
    for item in data["items"]:
        if item["id"] == item_id:
            item["status"] = "approved"
            item["approved_at"] = datetime.now().isoformat()
            save_analysis(data)
            return jsonify({"success": True, "item": item})

    return jsonify({"error": "Item not found"}), 404


@app.route('/items/<item_id>/reject', methods=['POST'])
def reject_item(item_id):
    """Reject a defect item"""
    data = load_analysis()
    for item in data["items"]:
        if item["id"] == item_id:
            item["status"] = "rejected"
            item["rejected_at"] = datetime.now().isoformat()
            save_analysis(data)
            return jsonify({"success": True, "item": item})

    return jsonify({"error": "Item not found"}), 404


@app.route('/items/<item_id>/edit', methods=['POST'])
def edit_item(item_id):
    """Edit item description"""
    req_data = request.json
    data = load_analysis()

    for item in data["items"]:
        if item["id"] == item_id:
            if not item.get("analysis"):
                item["analysis"] = {}
            if "description" in req_data:
                item["analysis"]["description"] = req_data["description"]
            if "severity" in req_data:
                item["analysis"]["severity"] = req_data["severity"]
            if "defect_type" in req_data:
                item["analysis"]["defect_type"] = req_data["defect_type"]
            item["edited_at"] = datetime.now().isoformat()
            save_analysis(data)
            return jsonify({"success": True, "item": item})

    return jsonify({"error": "Item not found"}), 404


@app.route('/items/<item_id>/reanalyze', methods=['POST'])
def reanalyze_item(item_id):
    """Mark item for re-analysis"""
    data = load_analysis()
    for item in data["items"]:
        if item["id"] == item_id:
            item["status"] = "awaiting_analysis"
            item["analysis"] = None
            save_analysis(data)
            return jsonify({"success": True, "message": "Marked for re-analysis. Ask Claude Code to analyze."})

    return jsonify({"error": "Item not found"}), 404


@app.route('/items/<item_id>/delete', methods=['POST'])
def delete_item(item_id):
    """Delete an item"""
    data = load_analysis()
    for i, item in enumerate(data["items"]):
        if item["id"] == item_id:
            # Delete image file
            filepath = Path(item["filepath"])
            if filepath.exists():
                filepath.unlink()
            # Remove from list
            data["items"].pop(i)
            save_analysis(data)
            return jsonify({"success": True})

    return jsonify({"error": "Item not found"}), 404


@app.route('/items/<item_id>/rename', methods=['POST'])
def rename_item(item_id):
    """Rename an item's image file to a descriptive name"""
    req_data = request.json
    new_name = req_data.get("new_name", "").strip()

    if not new_name:
        return jsonify({"error": "No new name provided"}), 400

    # Sanitize filename - remove special chars, replace spaces with underscores
    import re
    safe_name = re.sub(r'[^\w\s-]', '', new_name).strip().lower()
    safe_name = re.sub(r'[-\s]+', '_', safe_name)

    data = load_analysis()
    for item in data["items"]:
        if item["id"] == item_id:
            old_path = Path(item["filepath"])
            if not old_path.exists():
                return jsonify({"error": "Image file not found"}), 404

            # Keep original extension
            ext = old_path.suffix
            new_filename = f"{safe_name}{ext}"
            new_path = UPLOADS_DIR / new_filename

            # Handle collision
            counter = 1
            while new_path.exists() and new_path != old_path:
                new_filename = f"{safe_name}_{counter}{ext}"
                new_path = UPLOADS_DIR / new_filename
                counter += 1

            # Rename file
            if old_path != new_path:
                old_path.rename(new_path)

            # Update item
            item["filename"] = new_filename
            item["filepath"] = str(new_path)
            save_analysis(data)

            return jsonify({"success": True, "item": item, "new_filename": new_filename})

    return jsonify({"error": "Item not found"}), 404


@app.route('/report', methods=['GET'])
def generate_report():
    """Generate report of approved defects"""
    data = load_analysis()
    approved_items = [i for i in data["items"] if i["status"] == "approved"]

    report = {
        "report_id": datetime.now().strftime("%Y%m%d-%H%M%S"),
        "generated_at": datetime.now().isoformat(),
        "project": os.environ.get("PROCORE_PROJECT_NAME", "Construction Project"),
        "total_reviewed": len(data["items"]),
        "total_defects": len(approved_items),
        "defects": []
    }

    for item in approved_items:
        analysis = item.get("analysis") or {}
        report["defects"].append({
            "id": item["id"],
            "image": item["filename"],
            "original_name": item["original_name"],
            "description": analysis.get("description", "No description"),
            "type": analysis.get("defect_type", "other"),
            "severity": analysis.get("severity", "minor"),
            "room": analysis.get("room", ""),
            "trade": analysis.get("trade", ""),
            "location": analysis.get("location_in_image", ""),
            "details": analysis.get("details", ""),
            "recommended_action": analysis.get("recommended_action", ""),
            "estimated_repair_time": analysis.get("estimated_repair_time", ""),
            "confidence": analysis.get("confidence", ""),
            "identified_at": item["uploaded_at"]
        })

    # Save report
    report_file = REPORTS_DIR / f"{report['report_id']}_defects.json"
    with open(report_file, "w") as f:
        json.dump(report, f, indent=2)

    # Also save as latest
    latest_file = REPORTS_DIR / "latest_defects.json"
    with open(latest_file, "w") as f:
        json.dump(report, f, indent=2)

    return jsonify({
        "success": True,
        "report": report,
        "saved_to": str(report_file)
    })


@app.route('/clear', methods=['POST'])
def clear_session():
    """Clear all items and start fresh"""
    # Clear uploads
    for f in UPLOADS_DIR.iterdir():
        if f.is_file():
            f.unlink()

    # Clear analysis
    save_analysis({"items": []})

    return jsonify({"success": True, "message": "Session cleared"})


@app.route('/uploads/<filename>')
def serve_upload(filename):
    """Serve uploaded images"""
    return send_from_directory(UPLOADS_DIR, filename)


@app.route('/status')
def get_status():
    """Get system status"""
    return jsonify({
        "sdk": "claude-agent-sdk",
        "uploads_dir": str(UPLOADS_DIR),
        "analysis_file": str(ANALYSIS_FILE)
    })


if __name__ == '__main__':
    print("=" * 60)
    print("  AutoRover Local Punch List Analyzer")
    print("  Analyzed by Claude Code on request")
    print("=" * 60)
    print(f"  Upload directory:  {UPLOADS_DIR}")
    print(f"  Analysis file:     {ANALYSIS_FILE}")
    print(f"  Reports directory: {REPORTS_DIR}")
    print("")
    print("  Workflow:")
    print("  1. Upload images in the web UI")
    print("  2. Ask Claude Code: 'analyze the uploaded images'")
    print("  3. Review and approve/reject defects")
    print("  4. Generate report")
    print("")
    print("  Starting server at http://localhost:5000")
    print("=" * 60)

    app.run(host='0.0.0.0', port=5000, debug=True, threaded=True)
