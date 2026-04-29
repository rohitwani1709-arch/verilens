#!/usr/bin/env bash
# =============================================================================
# VeriLens — Full Project Setup Script
# Run from the verilens/ root directory
# =============================================================================

set -e
echo ""
echo "╔══════════════════════════════════════════╗"
echo "║        VeriLens Setup Script             ║"
echo "╚══════════════════════════════════════════╝"
echo ""

# ---------- Backend ----------
echo "▶ Setting up Python backend..."
cd backend

python3 -m venv .venv
source .venv/bin/activate

pip install --upgrade pip
pip install -r requirements.txt

echo "✓ Backend dependencies installed"
cd ..

# ---------- Frontend ----------
echo ""
echo "▶ Setting up React frontend..."
cd frontend
npm install
echo "✓ Frontend dependencies installed"
cd ..

echo ""
echo "╔══════════════════════════════════════════╗"
echo "║           Setup Complete! ✓              ║"
echo "╠══════════════════════════════════════════╣"
echo "║                                          ║"
echo "║  Start backend:                          ║"
echo "║  cd backend && source .venv/bin/activate ║"
echo "║  uvicorn main:app --reload --port 8000   ║"
echo "║                                          ║"
echo "║  Start frontend (new terminal):          ║"
echo "║  cd frontend && npm run dev              ║"
echo "║                                          ║"
echo "║  Open: http://localhost:5173             ║"
echo "╚══════════════════════════════════════════╝"
echo ""
