import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.api import generate

app = FastAPI(title="AutoBlueprint API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(generate.router)


@app.get("/healthz", include_in_schema=False)
def health_check():
    return {"status": "ok"}


# The development server keeps its existing JSON root response. A packaged
# deployment can opt in to serving the compiled frontend on the same origin.
# Register the static mount after API and health routes so they remain reachable.
frontend_directory = os.environ.get("AUTOBLUEPRINT_FRONTEND_DIR")
if frontend_directory:
    frontend_path = Path(frontend_directory).resolve()
    if not (frontend_path / "index.html").is_file():
        raise RuntimeError("AUTOBLUEPRINT_FRONTEND_DIR must contain a built index.html")
    app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")
else:
    @app.get("/")
    def read_root():
        return {"message": "AutoBlueprint Backend Online"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
