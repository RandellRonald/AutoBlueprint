from backend.storage.models import GeometryData
import backend.engine.constraints as C
import math

def generate_svg(data: GeometryData) -> str:
    # 1. Determine bounding box
    min_x, min_y = float('inf'), float('inf')
    max_x, max_y = float('-inf'), float('-inf')
    
    if not data.rooms:
        return "<svg></svg>"
        
    for w in data.walls:
        min_x = min(min_x, w.start_x, w.end_x)
        min_y = min(min_y, w.start_y, w.end_y)
        max_x = max(max_x, w.start_x, w.end_x)
        max_y = max(max_y, w.start_y, w.end_y)
        
    # Add padding
    padding = 1500 
    min_x -= padding
    min_y -= padding
    max_x += padding
    max_y += padding
    
    width = max_x - min_x
    height = max_y - min_y
    
    # SVG Header - White Background
    svg = f'<svg viewBox="{min_x} {min_y} {width} {height}" xmlns="http://www.w3.org/2000/svg" style="background:white;">'
    
    # 1. Draw Floor/Grid (Optional, let's keep it clean white as per CAD style)
    # svg += f'<rect x="{min_x}" y="{min_y}" width="{width}" height="{height}" fill="white" />'

    # 2. Draw Rooms (Fill - Transparent or White)
    # In CAD, rooms are just space defined by walls. 
    # We can draw a faint text label.
    
    for room in data.rooms:
        # ID/Labels
        cx = room.x + room.width/2
        cy = room.y + room.height/2
        
        # Room Name
        svg += f'<text x="{cx}" y="{cy}" font-family="Inter, sans-serif" font-weight="600" font-size="280" text-anchor="middle" fill="#000000">{room.type.upper()}</text>'
        
        # Dimensions / Area
        area_sqm = (room.width * room.height) / 1_000_000
        # Convert dimensions to meters
        w_m = room.width / 1000
        h_m = room.height / 1000
        svg += f'<text x="{cx}" y="{cy + 350}" font-family="Inter, sans-serif" font-weight="400" font-size="180" text-anchor="middle" fill="#000000">{w_m:.1f} x {h_m:.1f}m ({area_sqm:.1f}m²)</text>'

    # 3. Draw Doors (Arcs)
    # We draw doors BEFORE walls if walls are solid, OR walls cover them?
    # Usually walls are cut. `blueprint_svg` draws lines. 
    # We will draw white rectangles over the wall line to "cut" it, then the door swing.
    
    for d in data.doors:
        # Mask Wall
        # If Horizontal (rot=0)
        if abs(d.rotation) < 1:
            svg += f'<rect x="{d.x}" y="{d.y - C.WALL_THICKNESS/2}" width="{d.width}" height="{C.WALL_THICKNESS}" fill="white" />'
            # Swing Arc
            # Assuming CW swing "down" or "in"
            # Hinge at (d.x, d.y)
            # Path: M x,y L x, y+w A w,w 0 0 1 x+w,y
            # This is a 90 deg arc.
            # Adjust based on swing param if needed, but standardizing on "Inward" relative to room
            # Currently LayoutSolver just sets "cw".
            
            # Simple Arc for Standard Swing
            svg += f'<path d="M {d.x} {d.y} L {d.x} {d.y + d.width} A {d.width} {d.width} 0 0 1 {d.x + d.width} {d.y}" fill="none" stroke="#000000" stroke-width="20" />'
        
        else: # Vertical (rot=90)
            svg += f'<rect x="{d.x - C.WALL_THICKNESS/2}" y="{d.y}" width="{C.WALL_THICKNESS}" height="{d.width}" fill="white" />'
            # Swing Arc
            # Hinge at (d.x, d.y). Swing "Right" -> x+w
            svg += f'<path d="M {d.x} {d.y} L {d.x + d.width} {d.y} A {d.width} {d.width} 0 0 0 {d.x} {d.y + d.width}" fill="none" stroke="#000000" stroke-width="20" />'

    # 4. Draw Walls (Thick Black Lines w/ rounded caps or square)
    # To match image: Solid Black Poache or just thick lines.
    # Thick lines are easier for MVP.
    
    for w in data.walls:
        svg += f'<line x1="{w.start_x}" y1="{w.start_y}" x2="{w.end_x}" y2="{w.end_y}" stroke="#000000" stroke-width="{w.thickness}" stroke-linecap="square" />'

        # If wall thickness is large, the join might look messy. 
        # For High Fidelity, we'd polygonize the walls. But MVP: Thick lines ok.

    svg += '</svg>'
    return svg
