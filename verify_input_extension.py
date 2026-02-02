import sys
import json
from backend.storage.models import GenerateRequest, Plot, RoomRequirements, FloorRequirements, ExtendedFloor, PublicAreas, PrivateAreas, ServiceAreas
from backend.engine.layout_solver import LayoutSolver

def verify_extension():
    print("Verifying Extended Input Model...")
    
    # 1. Setup Request with Extended Data
    ext = ExtendedFloor(
        public=PublicAreas(dining=True, living_size="large"),
        private=PrivateAreas(master_bedroom=True, attached_toilets=[True]),
        service=ServiceAreas(store_room=True, work_area=True)
    )
    
    req = GenerateRequest(
        plot=Plot(width=15, length=20),
        floors=1,
        rooms=RoomRequirements(
            ground=FloorRequirements(
                bedrooms=2, 
                toilets=1, 
                kitchen=True, 
                extended=ext
            )
        )
    )
    
    try:
        solver = LayoutSolver(req, [])
        geo = solver.solve()
    except Exception as e:
        print(f"FAILED: Generation threw error: {e}")
        sys.exit(1)
        
    # 2. Check Rooms for specific types
    room_types = [r.type for r in geo.rooms]
    print(f"Generated Rooms: {room_types}")
    
    required = ["dining", "store", "work_area", "bedroom_master"]
    missing = [r for r in required if r not in room_types]
    
    if missing:
        print(f"FAILED: Missing extended rooms: {missing}")
        sys.exit(1)
        
    print("SUCCESS: Extended Model Verification Passed.")

if __name__ == "__main__":
    verify_extension()
