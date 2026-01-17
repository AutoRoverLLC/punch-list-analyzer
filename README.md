# AutoRover - Construction Punch List Analyzer

A local-first construction defect analysis system powered by Claude Code AI. Upload photos, get detailed AI analysis of construction defects, and generate professional punch list reports.

![AutoRover Theme](https://img.shields.io/badge/theme-dark-1e2028) ![Python](https://img.shields.io/badge/python-3.8+-blue) ![Flask](https://img.shields.io/badge/flask-3.0+-green)

## Features

- **AI-Powered Analysis**: Claude Code analyzes construction photos for defects
- **Detailed Reports**: Room, trade, severity, recommended actions, repair time estimates
- **Auto-Rename**: Images automatically renamed to descriptive filenames
- **Review Workflow**: Approve/reject defects before generating final report
- **Procore Integration**: Push approved defects to Procore punch lists
- **Dark Theme UI**: Professional interface inspired by AutoRover.com

## Quick Start

### 1. Clone & Install
```bash
git clone https://github.com/autorover/punch-list-analyzer.git
cd punch-list-analyzer
pip install flask python-dotenv
```

### 2. Start the Web UI
```bash
cd webapp
python app.py
```

### 3. Open Browser
```
http://localhost:5000
```

### 4. Upload & Analyze
1. Upload construction photos via the web interface
2. In Claude Code, say: `"analyze the uploaded images for construction defects"`
3. Review the AI analysis and approve/reject each item
4. Generate your punch list report

## Analysis Output

Each defect includes comprehensive details:

| Field | Description |
|-------|-------------|
| Description | Clear summary of the defect |
| Room | Location (Bathroom, Kitchen, etc.) |
| Trade | Responsible contractor (Carpentry, Plumbing, etc.) |
| Severity | minor / moderate / major / critical |
| Location | Where in the image |
| Details | Full context description |
| Recommended Action | How to fix it |
| Est. Repair Time | Time estimate |

## Example Analysis

**Before:** `IMG_5948.jpeg`
**After:** `bathroom_vanity_toe_kick_gap.jpeg`

```json
{
  "description": "Unfinished toe kick gap at base of bathroom vanity",
  "room": "Bathroom",
  "trade": "Carpentry/Millwork",
  "severity": "minor",
  "recommended_action": "Install matching toe kick panel",
  "estimated_repair_time": "30 minutes"
}
```

## Project Structure

```
punch-list-analyzer/
├── webapp/
│   ├── app.py              # Flask web server
│   ├── start.sh            # Quick start script
│   ├── templates/
│   │   └── index.html      # Web UI
│   ├── uploads/            # Uploaded images
│   └── analysis.json       # Session data
├── analyze.py              # CLI analysis script
├── push_to_procore.py      # Procore integration
├── config.env.example      # Configuration template
└── reports/                # Generated reports
```

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Main web interface |
| `/upload` | POST | Upload images |
| `/items` | GET | Get all items with stats |
| `/items/<id>/approve` | POST | Approve a defect |
| `/items/<id>/reject` | POST | Reject a defect |
| `/items/<id>/rename` | POST | Rename image file |
| `/report` | GET | Generate defect report |
| `/clear` | POST | Clear all items |

## Defect Categories

- **Drywall** - Cracks, holes, nail pops
- **Paint** - Peeling, uneven coverage, drips
- **Flooring** - Gaps, scratches, discolored tiles
- **Electrical** - Outlet issues, exposed wiring
- **Plumbing** - Leaks, stains, damage
- **Trim** - Gaps, damage, missing pieces
- **Door/Window** - Alignment, hardware issues
- **Ceiling** - Stains, cracks, sagging
- **Structural** - Major cracks, settling

## Severity Levels

| Level | Color | Description |
|-------|-------|-------------|
| Minor | Green | Cosmetic, low priority |
| Moderate | Yellow | Should be addressed |
| Major | Orange | Needs prompt attention |
| Critical | Red | Immediate action required |

## Configuration

Copy `config.env.example` to `.env` and configure:

```bash
# Procore Integration (optional)
PROCORE_CLIENT_ID=your-client-id
PROCORE_CLIENT_SECRET=your-client-secret
PROCORE_PROJECT_ID=your-project-id
```

## Requirements

- Python 3.8+
- Flask
- Claude Code CLI (for AI analysis)

## License

MIT License - See LICENSE file for details.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Submit a pull request

---

Built with Claude Code AI
