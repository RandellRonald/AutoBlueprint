import sys
import os

# Add project root to path
sys.path.append(os.getcwd())

from backend.storage.models import GenerateRequest, Plot, RoomRequirements, FloorRequirements
from backend.engine.validator import validate_input
from backend.engine.text_parser import parse_text_constraints
from backend.engine.layout_solver import LayoutSolver
from backend.renderer.blueprint_svg import generate_svg

def test_generation():
    print("Testing Generation...")
    
    # 1. Create Request
    req = GenerateRequest(
        plot=Plot(width=10, length=15),
        floors=2,
        rooms=RoomRequirements(
            ground=FloorRequirements(bedrooms=1, kitchen=True, toilets=1),
            first=FloorRequirements(bedrooms=2, toilets=1, garden=True)
        ),
        text_constraints="larger bedroom ground floor\nfirst floor garden yes"
    )
    
    # 2. Validate
    errors = validate_input(req)
    if errors:
        print("Validation Failed:", errors)
        sys.exit(1)
        
    # 3. Parse Constraint
    constraints = parse_text_constraints(req.text_constraints)
    print(f"Parsed {len(constraints)} constraints.")
    for c in constraints:
        print(f" - {c.target_room} ({c.floor}): {c.modifier_type} {c.modifier_value}")
        
    # 4. Solve
    try:
        solver = LayoutSolver(req, constraints)
        geo = solver.solve()
        print(f"Solver success. Generated {len(geo.rooms)} rooms and {len(geo.walls)} walls.")
    except Exception as e:
        print(f"Solver Exception: {e}")
        sys.exit(1)
        
    # 5. Render
    svg = generate_svg(geo)
    print(f"SVG generated, length: {len(svg)}")
    
    if len(geo.rooms) < 3:
        print("FAIL: Too few rooms generated.")
        sys.exit(1)
        
    print("SUCCESS: Logic verified.")

if __name__ == "__main__":
    test_generation()
