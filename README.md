# VeriLens — AI-Powered Manipulated Media Detection Platform

> Detect deepfakes, voice clones, and manipulated images with parallel forensic pipelines.

---

## Architecture Overview

```
verilens/
├── backend/                     # FastAPI + ML
│   ├── main.py                  # API endpoints, zero-retention logic, cache
│   ├── requirements.txt
│   ├── models/
│   │   └── database.py          # SQLAlchemy async schema (SQLite)
│   ├── services/
│   │   ├── vision_forensics.py  # MediaPipe + OpenCV visual analysis
│   │   ├── audio_forensics.py   # Librosa spectral audio analysis
│   │   └── cross_modal.py       # Cross-modal correlation & verdict engine
│   └── utils/
│       └── file_utils.py        # SHA-256, temp files, ffmpeg extraction
│
└── frontend/                    # React + Vite
    ├── src/
    │   ├── App.jsx              # Main dashboard
    │   ├── components/
    │   │   ├── DropZone.jsx     # react-dropzone upload component
    │   │   ├── AnalysisLoader.jsx  # Terminal-style loading state
    │   │   ├── ResultCard.jsx   # Full forensic results display
    │   │   └── HistorySidebar.jsx  # Analysis history
    │   └── utils/api.js         # Axios API client
    └── index.html
```

---

## Quick Start

### Prerequisites
- Python 3.9+
- Node.js 18+
- ffmpeg installed system-wide (`brew install ffmpeg` / `apt install ffmpeg`)

### 1. Backend
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
# → http://localhost:5173
```

Or use the setup script:
```bash
chmod +x setup.sh && ./setup.sh
```

---

## Engineering Constraints Implemented

### 1. Zero-Retention Privacy
- Media bytes are read into RAM, hashed, written to a `tempfile.mkstemp()` path
- After inference completes (in a `finally` block), `os.remove()` deletes the file
- Only the analysis result JSON is persisted to SQLite — never the media

### 2. Chunked / Large File Support
- Frontend: `axios` `onUploadProgress` tracks upload %
- Backend: FastAPI `UploadFile` streams with a 500 MB hard cap via `file.read(MAX+1)`
- FFmpeg extracts audio from video without loading entire file into Python memory

### 3. SHA-256 Cache
- Every file is hashed via `hashlib.sha256` before ML runs
- If the hash exists in SQLite, the cached result is returned instantly
- Eliminates re-processing of duplicate uploads

### 4. Cross-Modal Correlation
- If `|visual_score - audio_score| > 0.35` → **conflict** → verdict = `Suspicious`
- If visual confidence is high but image quality is low → verdict = `Suspicious`
- Prevents false `Fake` classifications from single-modality errors

---

## ML Pipelines

### Visual Forensics (`vision_forensics.py`)
| Check | Method | Fake Signal |
|---|---|---|
| Skin texture | Laplacian variance | GAN smoothing → variance < 80 |
| Edge coherence | Canny edge density | Splice boundaries |
| Lighting direction | LAB channel asymmetry | Shadow mismatch > 40 |
| Color noise | YUV chroma std | AI images have std < 8 |
| Facial geometry | MediaPipe 468-point mesh | Eye asymmetry, iris size diff |

### Audio Forensics (`audio_forensics.py`)
| Check | Method | Fake Signal |
|---|---|---|
| Spectral flatness | `librosa.spectral_flatness` | TTS > 0.15 |
| Spectral flux | STFT frame differences | Low CV = synthetic |
| MFCC deltas | Velocity / acceleration | Smooth = no co-articulation |
| Pitch stability | `librosa.pyin` F0 | CV < 0.04 = robotic |
| HNR | HPSS harmonic ratio | > 25 dB = too clean |
| ZCR | Zero crossing rate | std < 0.02 = robotic |

---

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | API health check |
| `POST` | `/analyze` | Upload and analyze a media file |
| `GET` | `/history` | Paginated analysis history |
| `GET` | `/history/{hash}` | Lookup result by SHA-256 |

### Example response
```json
{
  "verdict": "Suspicious",
  "confidence": 0.71,
  "explanation": "Cross-modal conflict detected: visual analysis indicates high anomaly (0.68) while audio shows minimal artifacts (0.18)...",
  "visual_score": 0.68,
  "audio_score": 0.18,
  "cross_modal_conflict": true,
  "low_quality_flag": false,
  "processing_ms": 1842,
  "cached": false,
  "visual_details": { ... },
  "audio_details": { ... }
}
```

---

## License
MIT — Build responsibly.
