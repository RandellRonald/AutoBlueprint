from fastapi import APIRouter, HTTPException
from backend.storage.models import GenerateRequest, GenerateResponse, GeometryData
from backend.engine.validator import validate_input
from backend.engine.text_parser import parse_text_constraints
from backend.engine.layout_solver import LayoutSolver
from backend.renderer.blueprint_svg import generate_svg
from backend.renderer.model_3d import generate_3d_data
import logging

router = APIRouter()
logger = logging.getLogger(__name__)

@router.post("/generate", response_model=GenerateResponse)
async def generate_blueprint(request: GenerateRequest):
    # 1. Validation
    errors = validate_input(request)
    if errors:
        return GenerateResponse(svg="", geometry=GeometryData(), errors=errors)
        
    # 2. Text Parsing
    text_constraints = parse_text_constraints(request.text_constraints)
    
    # 3. Solver
    try:
        solver = LayoutSolver(request, text_constraints)
        geometry = solver.solve()
    except Exception as e:
        logger.error(f"Solver failed: {e}")
        return GenerateResponse(svg="", geometry=GeometryData(), errors=[f"Generation failed: {str(e)}"])
        
    # 4. Rendering
    svg_output = generate_svg(geometry)
    
    # 5. Response
    # Note: frontend needs 3D data too, but the spec says /generate returns { svg, geometry, errors }.
    # The geometry field in response is strictly GeometryData (rooms, walls).
    # The frontend might derive 3D from that or we add a field?
    # Spec section 12 API CONTRACT: Response: { svg, geometry, errors }
    # But Section 2. Rendering says "3D: Use Three.js to extrude the backend geometry JSON".
    # So returning GeometryData is enough if frontend does extrusion?
    # BUT Spec Section 12 says "3D Data Generation... Output JSON mesh format...".
    # Ideally we should include it.
    # However, GeometryData model has (rooms, walls). This IS the backend geometry.
    # The SVG is pre-rendered. The 3D is derived.
    # I will stick to returning the raw GeometryData. The frontend can use it or I can populate a field if needed.
    # "Backend validates. The Solver... Backend computes all geometry."
    # The `GeometryData` contains Walls. The frontend uses Walls to build 3D.
    # This matches.
    
    return GenerateResponse(
        svg=svg_output,
        geometry=geometry,
        errors=[]
    )
