# ECW STAC Metadata Generator — Web Edition

A modern web application for generating [STAC](https://stacspec.org/) metadata from ECW raster tiles. Replaces the original PyQt5 desktop GUI with a responsive, browser-based interface.

## Features

- Upload ECW files via drag-and-drop or point to a server-side folder
- Fill in STAC metadata (collection, temporal, platform, providers, etc.)
- Live processing log streamed to the browser
- Preview & download generated STAC Item JSON files
- Dark-mode UI with sectioned form layout
- Save/load configuration for reuse across sessions

## Architecture

```
metadata-stac/
├── app/
│   ├── main.py              # FastAPI server + routes
│   └── stac_processor.py    # GDAL-based STAC item generation logic
├── static/
│   ├── index.html           # Single-page frontend (Tailwind CSS)
│   └── app.js               # Frontend logic (vanilla JS)
├── gui/
│   └── metadata_gui.py      # Original PyQt5 app (reference)
├── requirements.txt
└── README.md
```

## Quick Start

### Prerequisites

- Python 3.10+
- GDAL Python bindings (`pip install GDAL` or use OSGeo4W / conda)

### Installation

```bash
pip install -r requirements.txt
```

### Run

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Then open [http://localhost:8000](http://localhost:8000) in your browser.

## Usage

1. **Source**: Upload `.ecw` files or enter a server folder path containing ECW tiles.
2. **Fill metadata**: Collection ID, dates, platform/constellation, GSD, providers, etc.
3. **Generate**: Click "Generate STAC Metadata" — progress streams to the log panel.
4. **Download**: Preview individual items or download all as a ZIP.

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET`  | `/` | Serves the web UI |
| `POST` | `/api/generate` | Generate STAC items (multipart form or JSON) |
| `GET`  | `/api/jobs/{job_id}` | Get job status and item list |
| `GET`  | `/api/jobs/{job_id}/items/{item_id}` | Get a single STAC item JSON |
| `GET`  | `/api/jobs/{job_id}/download` | Download all items as ZIP |

## License

MIT
