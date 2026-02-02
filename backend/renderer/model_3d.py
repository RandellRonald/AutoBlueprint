from backend.storage.models import GeometryData
import math

def generate_3d_data(data: GeometryData) -> dict:
    scene_objects = []
    
    # 1. Floor Slab
    if not len(data.walls):
        return {"objects": []}
    
    bounds = get_bounds(data)
    scene_objects.append({
        "type": "box",
        "position": [(bounds['min_x'] + bounds['max_x'])/2, -100, (bounds['min_y'] + bounds['max_y'])/2],
        "size": [bounds['w'], 200, bounds['h']],
        "color": "#e2e8f0"
    })
    
    wall_height = 3000
    
    # 2. Process Walls (Split by Doors)
    # We iterate over walls and check for overlapping doors.
    # If a door overlaps, we split the wall into left/right segments + header.
    # For MVP: Vertical split only.
    
    for r in data.rooms:
        # We know walls are generated around rooms.
        # But data.walls is a flat list. Doors don't have explicit wall ref in MVP logic (just x,y).
        # We need to map doors to walls.
        pass

    # Better approach: Iterate walls, find doors on this wall segment.
    for w in data.walls:
        # Find doors on this wall
        doors_on_wall = []
        for d in data.doors:
            if is_door_on_wall(d, w):
                doors_on_wall.append(d)
                
        if not doors_on_wall:
            # Render full wall
            add_wall(scene_objects, w.start_x, w.start_y, w.end_x, w.end_y, w.thickness, wall_height)
        else:
            # Split wall
            # Assume wall is horizontal (for MVP logic simplification) or vertical.
            # Get axis.
            is_horiz = abs(w.start_y - w.end_y) < 1
            
            if is_horiz:
                # Sort doors by X
                doors_on_wall.sort(key=lambda d: d.x)
                curr_x = min(w.start_x, w.end_x)
                end_x = max(w.start_x, w.end_x)
                y = w.start_y
                
                for d in doors_on_wall:
                    # Wall segment before door
                    if d.x > curr_x:
                        add_wall(scene_objects, curr_x, y, d.x, y, w.thickness, wall_height)
                    
                    # Door gap (Do not draw wall here, or draw Header)
                    # Header: Above door height (e.g. 2100 to 3000)
                    door_h = 2100
                    add_wall(scene_objects, d.x, y, d.x + d.width, y, w.thickness, wall_height - door_h, y_offset=door_h)
                    
                    curr_x = d.x + d.width
                    
                # Last segment
                if curr_x < end_x:
                    add_wall(scene_objects, curr_x, y, end_x, y, w.thickness, wall_height)
            else:
                # Vertical Logic (Not implemented in layout_solver yet for doors, but for completeness)
                # ... 
                # For MVP solver, doors are only on bottom horizontal walls.
                add_wall(scene_objects, w.start_x, w.start_y, w.end_x, w.end_y, w.thickness, wall_height)

    return {"objects": scene_objects}

def is_door_on_wall(door, wall):
    # Simple check: distance from point to line segment is 0 (or small epsilon)
    # And point is within segment bounds.
    # Vertical distance
    if abs(wall.start_y - wall.end_y) < 1: # Horizontal wall
        if abs(door.y - wall.start_y) < 10: # Close in Y
             # Check X overlap
             min_x = min(wall.start_x, wall.end_x)
             max_x = max(wall.start_x, wall.end_x)
             if door.x >= min_x - 1 and (door.x + door.width) <= max_x + 1:
                 return True
    return False

def add_wall(scene, sx, sy, ex, ey, thick, height, y_offset=0):
    length = ((ex - sx)**2 + (ey - sy)**2)**0.5
    if length < 1: return
    
    cx = (sx + ex) / 2
    cy = (sy + ey) / 2
    
    # 3D Position
    # y lines map to z in 3D
    # height is y in 3D
    
    # Rotation
    rotation = 0
    size = [length, height, thick]
    
    if abs(ex - sx) < 1: # Vertical wall (in 2D)
        rotation = 90
        # For vertical wall, length is Z dimension? No, size is local.
        # Box geometry args: width, height, depth.
        # If rotated 90 deg around Y:
        # width axis aligns with Z.
        pass 
    
    # Actually my Canvas3D logic handles rotation:
    # rotation={[0, -angle, 0]}
    # And uses length for X width.
    
    scene.append({
        "type": "wall",
        "position": [cx, y_offset + height/2, cy],
        "size": size,
        "rotation_y": 0 if abs(ex-sx) > abs(ey-sy) else 1.5708,
        "color": "#ffffff",
        # We need raw coords for the frontend logic or pre-computed?
        # Canvas3D expects "wall" object with start_x... wait.
        # Canvas3D iterates `geometry.walls`. 
        # BUT this function returns `{"objects": [...]}`. 
        # The frontend `CenterPanel` passes `data.geometry` to `Canvas3D`.
        # `data.geometry` comes from `GenerateResponse`.
        # `GenerateResponse` has `geometry: GeometryData`.
        # `GeometryData` has `walls: List[Wall]`.
        # `model_3d.py` output is NOT currently used by Frontend!
        # The Frontend `Canvas3D` uses `geometry.walls` directly!
    })
    
    # CRITICAL: The frontend logic for 3D is in `Canvas3D.jsx` using `geometry.walls`.
    # `model_3d.py` is effectively dead code unless I change the API response or Frontend.
    # The API returns `geometry` (walls/rooms) and `svg`. 
    # To fix "3D follow 2D" (doors), I must either:
    # A) Change `Canvas3D.jsx` to process doors.
    # B) Change `geometry.walls` in the Python solver to be pre-split segments?
    
    # Option B is better for "Backend Authority".
    # If I split walls in `layout_solver` or a post-processing step before returning geometry?
    # BUT `blueprint_svg` relies on walls too. If I split walls, SVG might draw lines with gaps?
    # Actually, SVG WANTS gaps for doors!
    # "Draw walls... Stroke". If wall has gap, stroke breaks. Perfect.
    # So if I split the walls in the Backend constraints/solver step, BOTH 3D and 2D improve.
    
    # So I should NOT edit `model_3d.py`. I should edit `layout_solver.py`'s `_generate_walls` method!
