# Project Phases

This file records the implementation phases completed so far and the next scientific phase that should guide future work.

## Phase 1: Setup and Project Initialization

Status: complete

- Created the React and TypeScript frontend scaffold.
- Established the Python backend folder.
- Set the project around a Yalahau Maya wetland simulation concept.

## Phase 2: Core Simulation Engine

Status: complete

- Built the first backend simulation loop.
- Added WebSocket streaming from the backend to the frontend.
- Represented agents, grid cells, seasonal state, health, actions, and resource production.

## Phase 3: Hypothesis Testing Framework

Status: complete

- Added a swidden versus periphyton comparison path.
- Tracked strategy-level metrics for population and caloric output.
- Added a preloaded Fedick hypothesis scenario in the frontend.

## Phase 4: UI Dashboard Redesign

Status: complete

- Added a canvas map view for the 20 by 20 Yalahau environment.
- Added a tabbed sidebar for agents, sites, hypothesis metrics, and logs.
- Added Recharts panels for strategy calories and population survival.

## Phase 5: Port Reconfiguration

Status: complete

- Moved the Vite frontend to port `3333`.
- Moved the FastAPI backend to port `8888`.
- Updated the frontend WebSocket target to `ws://localhost:8888/ws`.

## Phase 6: Settlement System

Status: complete

- Added settlement data: name, position, population, food stores, buildings, agriculture level, and trade partners.
- Rendered settlements on the canvas as named building clusters.
- Added agriculture production around settlements.
- Added population growth and starvation pressure.
- Added simple inter-settlement trade routes and food exchange.

## Phase 6.5: Concordia LLM Backend Integration

Status: complete locally

- Copied the reference `concordia_layer` architecture into `backend/concordia_layer`.
- Added Concordia prefabs for Maya settlers and the wetland game master.
- Added Gemini-backed language model and embedding factory code.
- Replaced the backend entrypoint with a FastAPI server that creates Concordia runs and streams translated state updates to the existing frontend.
- Kept the frontend contract stable by emitting `state_update` WebSocket messages.

## Phase 7: Scientific Hardening

Status: proposed next phase

This is the next recommended phase if the goal is a robust scientific simulator instead of only an interactive demo.

- Define explicit research questions, hypotheses, independent variables, dependent variables, and falsifiable outcomes.
- Move all tunable ecological and demographic constants into versioned scenario config files.
- Add parameter provenance notes that cite the source or assumption behind each value.
- Add seeded reproducibility so the same config can produce comparable runs.
- Add batch experiments for multiple seeds and scenario variants.
- Add sensitivity analysis for rainfall, fertility, periphyton productivity, swidden yield, population growth, mortality, travel cost, and trade distance.
- Add validation scenarios with expected qualitative outcomes.
- Export run outputs as structured JSON or CSV for downstream analysis.
- Add a scientific report artifact that summarizes scenario config, run metadata, plots, and interpretation limits.

## Phase 8: Research-Grade Usability

Status: future

- Add a scenario editor for experiment design.
- Add run comparison views for multiple experiments.
- Add persistent run storage.
- Add provenance-aware charts and downloadable reports.
- Add documentation that separates supported conclusions from exploratory model behavior.
