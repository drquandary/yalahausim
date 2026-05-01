# Yalahau Maya Wetland Simulator

Yalahau is an agent-based simulation of ancient Maya wetland settlement, agriculture, and survival strategies. It combines a React dashboard with a FastAPI backend and a Concordia/Gemini simulation layer so agents can observe the environment, reason in natural language, and act within a wetland ecology model.

The current model focuses on the Yalahau region of northern Quintana Roo, comparing swidden agriculture with periphyton-supported wetland cultivation while tracking settlement growth, water conditions, calories, trade, and agent health.

## Current Status

The project has completed phases 1 through 6. The next intended work is phase 7: scientific hardening, including calibration, sensitivity testing, validation scenarios, reproducible runs, and provenance tracking.

See [docs/PHASES.md](docs/PHASES.md) for the phase history and proposed next phase.

## Architecture

- Frontend: React, TypeScript, Vite, Recharts, and canvas rendering.
- Backend: FastAPI WebSocket server on port `8888`.
- Simulation layer: Concordia prefabs, game master components, Gemini LLM calls, and resource/state extraction.
- Frontend port: `3333`.
- WebSocket URL: `ws://localhost:8888/ws`.

## Setup

Install frontend dependencies:

```powershell
npm install
```

Install backend dependencies:

```powershell
.\backend\venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

Create a local environment file from `.env.example` and set `GEMINI_API_KEY`.

## Run

Start the backend from the project root:

```powershell
.\backend\venv\Scripts\python.exe -m uvicorn backend.main:app --reload --port 8888
```

Start the frontend:

```powershell
npm run dev
```

Open `http://localhost:3333` and use the dashboard controls to start the simulation.

## Repository Notes

Do not commit local virtual environments, `.env` files, build output, generated caches, or `node_modules`. The repository intentionally includes `.env.example` but not any real API key.
