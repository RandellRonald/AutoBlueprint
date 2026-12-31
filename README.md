# AutoBlueprint  
**Rule-Based Architectural Blueprint Generator (2D + 3D)**

[![CI](https://github.com/RandellRonald/AutoBlueprint/actions/workflows/ci.yml/badge.svg)](https://github.com/RandellRonald/AutoBlueprint/actions/workflows/ci.yml)

AutoBlueprint is a **backend-driven architectural planning system** that generates realistic residential house blueprints using **deterministic rules**, not free-form AI guessing.

This project is built to demonstrate **strong software engineering fundamentals**, including constraint-based logic, clean backend architecture, geometry handling, and safe frontend–backend separation.

It is an engineering portfolio project under active development.

---

## Why This Project Matters (For Recruiters)

Most “AI design” tools focus on visuals and ignore correctness.  
AutoBlueprint does the opposite.

It proves the ability to:
- Translate real-world domain rules into software logic
- Design deterministic algorithms instead of relying on randomness
- Build backend systems that strictly control frontend behavior
- Handle geometry, validation, and error states cleanly
- Extend a system without breaking existing functionality

This project reflects **real engineering work**, not a tutorial build.

---

## What AutoBlueprint Does

### Core Features
- Generates **accurate 2D architectural blueprints** (SVG)
- Derives **3D models** directly from 2D geometry
- Uses **real-world measurements** (mm and meters)
- Refuses to generate architecturally invalid layouts

### Functional House Modeling
- Public areas (living, dining, hall)
- Private areas (bedrooms, attached toilets, master bedroom)
- Service areas (kitchen, work area, store room)
- Circulation (corridor, lobby, staircase)
- External features (parking, sit-out, balcony, garden)

### Circulation and Door Logic
- Circulation-first planning
- Logical door placement using adjacency graphs
- Prevents invalid layouts such as toilets opening into living spaces

### Post-Generation Editing
- Apply controlled text constraints to regenerate layouts through the backend
- Direct room dragging and dimension editing are planned, not yet implemented

### Export Support
- SVG (primary blueprint format)
- PDF and PNG
- Geometry JSON
- 3D visualization (a separate model export is not yet implemented)

---

## System Architecture

AutoBlueprint follows a **backend-authoritative architecture**: the React client sends its request to FastAPI's `POST /generate`, which validates the input, solves the layout and returns SVG plus geometry JSON.

### Key Principle
> The frontend never decides layout logic.  
> The backend is the single source of truth.

---

## Deployment architecture

The same-origin production mode packages React and FastAPI in one non-root container. It needs no database credentials, reverse-proxy configuration or separate frontend hosting.

```mermaid
flowchart LR
    Browser -->|GET / and assets| UI["Compiled React frontend"]
    Browser -->|POST /generate| API["FastAPI"]
    Health["Container probe"] -->|GET /healthz| API

    subgraph Image["One deployment container"]
        UI
        API --> Engine["Layout engine and SVG renderer"]
    end
```

## Folder Structure

```
AutoBlueprint/
├── .github/workflows/ci.yml    # Backend, frontend and container checks
├── Dockerfile                  # Multi-stage, non-root runtime image
├── .dockerignore               # Source-only build context
├── backend/
│   ├── api/generate.py        # Blueprint-generation endpoint
│   ├── engine/               # Validation, solver and constraints
│   ├── renderer/             # SVG and 3D geometry rendering
│   ├── storage/models.py      # Pydantic request and response models
│   ├── main.py                # FastAPI entry point
│   ├── requirements.txt      # Direct dependencies and supported ranges
│   └── constraints.txt       # Exact audited/tested Python 3.12 versions
├── frontend/
│   ├── src/components/       # User controls and 2D/3D canvases
│   ├── src/services/api.js    # Calls the backend
│   ├── src/App.jsx
│   ├── package-lock.json
│   └── package.json
├── tests/test_api_smoke.py    # Live HTTP smoke tests
├── scripts/smoke_packaged_app.py # Tests a built UI and API over HTTP
├── verify_logic.py           # Layout regression check
├── verify_logic_v2.py        # Circulation regression check
├── verify_input_extension.py # Extended model regression check
└── README.md
```

---

## Technology Stack

### Backend
- Python 3.12 (tested Linux runtime)
- FastAPI
- Shapely (geometry processing)
- Deterministic, grid-based layout engine

### Frontend
- React
- Plain CSS (no UI frameworks)
- SVG for 2D rendering
- Three.js for 3D visualization

---

## Run locally

The repository currently contains previously checked-in dependency directories. The new ignore rules prevent adding new local build artifacts but do not remove files already tracked. For a clean checkout that avoids downloading the vendored dependencies:

```bash
git clone --filter=blob:none --sparse https://github.com/RandellRonald/AutoBlueprint.git
cd AutoBlueprint
git sparse-checkout set --no-cone '/README.md' '/Dockerfile' '/.dockerignore' '/scripts/' '/backend/' '!/backend/**/__pycache__/' '/frontend/src/' '/frontend/index.html' '/frontend/package.json' '/frontend/package-lock.json' '/frontend/vite.config.js' '/tests/' '/verify_*.py' '/screenshots/'
```

Use Python 3.12 and Node.js 22 (the CI versions). From the repository root:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt -c backend/constraints.txt
python -m uvicorn backend.main:app --reload
```

The API is available at `http://127.0.0.1:8000`; interactive API docs are at `http://127.0.0.1:8000/docs`.

In a second terminal, from the root:

```bash
cd frontend
npm ci
npm run dev
```

Open the URL printed by Vite (normally `http://localhost:5173`). Its development proxy forwards generation requests to FastAPI. Keep the development server on loopback; do not expose it to an untrusted network. Use the packaged production runtime for deployment.

## Run the packaged deployment with Docker

From the project root (Docker installed):

```bash
docker build -t autoblueprint:local .
docker run --rm -p 127.0.0.1:8000:8000 --read-only --tmpfs /tmp \
  --cap-drop ALL --security-opt no-new-privileges autoblueprint:local
```

Open `http://127.0.0.1:8000` to use the compiled UI. The browser uses the same origin for `POST /generate`; `/docs` remains available, and `GET /healthz` returns `{"status":"ok"}`. The image uses a non-root UID, does not require secrets, and includes a container health check.

- `PORT` controls the container's listening port (default `8000`); map the matching port when running it.
- `AUTOBLUEPRINT_FRONTEND_DIR` opts into serving a prebuilt frontend. It is set by the image and must contain `index.html`; leave it unset to keep the original API-only development mode.
- For cloud deployment, use a managed HTTPS ingress in front of the configured container port. This repository provides a validated deployment image, not a live cloud service.

With the container running, execute the packaged-app HTTP checks:

```bash
python scripts/smoke_packaged_app.py http://127.0.0.1:8000
```

### AWS infrastructure lab (prepared, not deployed)

The private-access [AWS demo runbook](docs/aws-demo.md) covers AutoBlueprint on EC2 with Terraform, VPC/IAM/Security Group, ECR, opt-in GitHub OIDC deployment, CloudWatch logs and alarms, SSM port forwarding, immutable-digest rollback, security and cost estimates. The [infrastructure configuration](infra/aws/) includes Terraform mock-provider and deployment-script tests. AWS provisioning and deployment remain intentionally unexecuted until account-owner approval.

## Automated checks

GitHub Actions runs a clean frontend production build, layout and live API checks, plus an actual Docker build and packaged-app HTTP smoke test on pull requests and pushes to `main`. The workflow uses fresh dependencies, separate jobs, narrow read-only repository permissions, and no deployment credentials. The container check runs with a read-only root filesystem, all Linux capabilities dropped, and an explicit non-root UID. It does not deploy the application.

To run the same checks locally (activate the Python environment first):

```bash
python verify_logic.py
python verify_logic_v2.py
python verify_input_extension.py
python -m unittest discover -s tests -v
npm --prefix frontend run build
```

The HTTP tests start a temporary loopback FastAPI server, test health and valid generation, then verify domain and schema validation errors. They stop the server automatically.

## Dependency maintenance

The frontend lockfile is installed with `npm ci`. The Python development setup, CI and runtime image use `backend/constraints.txt` alongside the direct requirements to keep the tested Python 3.12/Linux resolution reproducible. Refresh constraints and lockfiles deliberately, then run both dependency audits and the build, API and container checks.

Run the npm audits from the project root:

```bash
npm --prefix frontend audit
npm --prefix frontend audit --omit=dev
```

Audit the exact Python package set with the standalone `pip-audit` tool:

```bash
pip-audit -r backend/constraints.txt --no-deps
```

The UI is served as compiled static assets in the production image; Vite's development server and Node.js are not installed in that image. The previous Vite and esbuild advisories were addressed by the tested security-supported Vite 6.4.6 release and esbuild 0.25.12 resolution ([Vite advisory](https://github.com/advisories/GHSA-p4f5-76q4-ffq7), [esbuild advisory](https://github.com/advisories/GHSA-67mh-4wv8-2f99)). Continue auditing for new findings and keep the development server on loopback.

## Engineering Highlights

- Deterministic algorithms, no randomness
- Grid-based geometry (300mm module)
- Strict validation before and after generation
- Backend-controlled edit operations
- Clean separation of concerns
- Additive feature design to avoid regressions

---

## What This Project Is Not

- Not a free-draw CAD tool
- Not a creative AI generator
- Not a structural engineering system
- Not a visual-only demo

This is a **constraint-based planning engine**.

---

## Ideal Use Cases

- Architecture and civil engineering students
- Early-stage residential planning
- Draft-level blueprint exploration
- Software engineers interested in:
  - Geometry processing
  - Constraint solvers
  - Backend-driven systems

---

## Project Status

Active development.

Core systems implemented:
- Layout generation
- Circulation and door logic
- Constraint-based regeneration
- SVG, PNG, PDF-print and geometry JSON export
- Validation and error handling

The CI checks provide regression coverage; they do not constitute architectural or structural safety certification.

---

## Author Note

This project was built to demonstrate:
- Strong backend system design
- Real-world problem modeling
- Clean, maintainable architecture
- Engineering discipline over shortcuts

---

## Gallery

### 2D Logic View
![2D View](screenshots/2d_view.png)

### 3D Model Generation
![3D View](screenshots/3d_view.png)

### Modern Export Controls
![Export Menu](screenshots/export_dropdown.png)

### High-Fidelity Print Support
![Print Preview](screenshots/print_preview.png)
