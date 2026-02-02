import sys
import json
from backend.storage.models import GenerateRequest, Plot, RoomRequirements, FloorRequirements
from backend.engine.layout_solver import LayoutSolver

def verify_circulation():
    print("Verifying Circulation Logic...")
    
    # 1. Setup Request
    req = GenerateRequest(
        plot=Plot(width=15, length=20),
        floors=1,
        rooms=RoomRequirements(
            ground=FloorRequirements(bedrooms=2, toilets=1, kitchen=True, garden=False)
        )
    )
    
    try:
        solver = LayoutSolver(req, [])
        geo = solver.solve()
    except Exception as e:
        print(f"FAILED: Generation threw error: {e}")
        sys.exit(1)
        
    # 2. Check Rooms
    room_types = [r.type for r in geo.rooms]
    print(f"Generated Rooms: {room_types}")
    
    if "corridor" not in room_types:
        print("FAILED: No corridor generated.")
        sys.exit(1)
        
    if "entry" not in room_types:
        print("FAILED: No entry generated.")
        sys.exit(1)
        
    # 3. Check Doors
    # We expect doors for connecting rooms.
    # Total rooms roughly 1(E) + 1(L) + 1(K) + 2(B) + 1(T) + 1(C) = 7 rooms.
    # Connections: E-L, L-C, C-K, C-B1, C-B2, C-T1 -> 6 connections = 6 doors minimum.
    
    print(f"Generated Doors: {len(geo.doors)}")
    
    if len(geo.doors) < 5:
        print("FAILED: Too few doors for connectivity.")
        sys.exit(1)
        
    # 4. Check "Spine" (Corridor Height)
    corr = next(r for r in geo.rooms if r.type == "corridor")
    print(f"Corridor Dimensions: {corr.width} x {corr.height}")
    
    if corr.height < 1000:
        print("WARNING: Corridor seems very short.")

    print("SUCCESS: Logic Verification Passed.")

if __name__ == "__main__":
    verify_circulation()
