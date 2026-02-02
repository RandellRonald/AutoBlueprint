# AutoBlueprint  
**Rule-Based Architectural Blueprint Generator (2D + 3D)**

AutoBlueprint is a **backend-driven architectural planning system** that generates realistic residential house blueprints using **deterministic rules**, not free-form AI guessing.

This project is built to demonstrate **strong software engineering fundamentals**, including constraint-based logic, clean backend architecture, geometry handling, and safe frontend–backend separation.

It is designed and implemented as a **production-grade system**, not a prototype.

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
- Move and resize rooms using mouse drag
- Add rooms and partitions using controlled templates
- Every edit is validated by the backend before applying

### Export Support
- SVG (primary blueprint format)
- PDF and PNG
- Geometry JSON
- Optional 3D model export

---

## System Architecture

AutoBlueprint follows a **strict backend-authoritative architecture**.

### Key Principle
> The frontend never decides layout logic.  
> The backend is the single source of truth.

---

## Folder Structure

```
autoblueprint/
├── backend/
│ ├── app/
│ │ ├── api/
│ │ │ ├── generate.py # Blueprint generation endpoint
│ │ │ └── modify.py # Post-generation edit handling
│ │ ├── engine/
│ │ │ ├── validator.py # Input and feasibility validation
│ │ │ ├── layout_solver.py # Deterministic layout algorithm
│ │ │ ├── geometry.py # Shapely-based geometry operations
│ │ │ ├── text_parser.py # Controlled instruction parsing
│ │ │ └── edit_handler.py # Drag/edit validation logic
│ │ ├── renderer/
│ │ │ ├── svg_generator.py # SVG blueprint rendering
│ │ │ └── mesh_generator.py # 3D mesh generation
│ │ ├── storage/
│ │ │ ├── models.py # Data models
│ │ │ └── database.py # SQLite integration
│ │ └── main.py # FastAPI entry point
│ ├── tests/
│ │ ├── test_solver.py
│ │ ├── test_constraints.py
│ │ └── test_api.py
│ └── requirements.txt
│
├── frontend/
│ ├── src/
│ │ ├── components/
│ │ │ ├── LeftPanel/ # Input controls
│ │ │ ├── CenterPanel/ # SVG / 3D canvas
│ │ │ └── RightPanel/ # Modifiers and status
│ │ ├── pages/
│ │ │ └── Builder.jsx
│ │ ├── services/
│ │ │ └── api.js # Backend communication
│ │ ├── styles/
│ │ │ ├── globals.css
│ │ │ └── layout.css
│ │ └── App.jsx
│ ├── index.html
│ └── package.json
│
└── README.md
```

---

## Technology Stack

### Backend
- Python 3.10+
- FastAPI
- Shapely (geometry processing)
- SQLite
- Deterministic, grid-based layout engine

### Frontend
- React
- Plain CSS (no UI frameworks)
- SVG for 2D rendering
- Three.js for 3D visualization

---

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
- Post-generation editing
- Export pipeline
- Validation and error handling

All new features are added without breaking existing logic.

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
