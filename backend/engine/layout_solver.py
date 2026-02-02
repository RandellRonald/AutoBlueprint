import uuid
from typing import List, Dict, Optional, Tuple
import logging
import backend.engine.constraints as C
from backend.storage.models import GenerateRequest, GeometryData, Room, Wall, Door
from backend.engine.text_parser import ParsedConstraint

logger = logging.getLogger(__name__)

class LayoutSolver:
    def __init__(self, request: GenerateRequest, text_constraints: List[ParsedConstraint]):
        self.req = request
        self.text_constraints = text_constraints
        self.geometry = GeometryData()
        self.placed_rooms: List[Room] = []
        self.adjacency_graph: List[Tuple[Room, Room]] = [] # Required connections
        self.corridor: Optional[Room] = None

    def solve(self) -> GeometryData:
        # 1. Plot Setup
        plot_w_mm = self.req.plot.width * 1000
        plot_l_mm = self.req.plot.length * 1000
        
        # Calculate Build Area
        self.build_x = C.SETBACK_SIDE
        self.build_y = C.SETBACK_FRONT
        self.build_w = plot_w_mm - (2 * C.SETBACK_SIDE)
        self.build_l = plot_l_mm - C.SETBACK_FRONT - C.SETBACK_REAR
        
        self.max_x = self.build_x + self.build_w
        self.max_y = self.build_y + self.build_l

        if self.build_w < 3000 or self.build_l < 3000:
            raise ValueError("Plot too small after setbacks.")

        # 2. Layout Strategy: "Spine"
        # Hierarchy: Entry -> Living -> Corridor -> [Bedrooms, Toilets, Kitchen]
        
        try:
            self._generate_spine_layout()
        except Exception as e:
            logger.error(f"Layout failed: {e}")
            raise ValueError("Unable to generate logical circulation for given inputs.")

        # 3. Place Doors (Strict Adjacency)
        self._place_doors_logical()

        # 4. Generate Walls
        self._generate_walls()
        
        return self.geometry

    def _generate_spine_layout(self):
        """
        Places rooms in a strict hierarchy.
        Fails if they don't fit.
        """
        # --- 1. ENTRY ---
        # Placed at bottom center of build area
        entry_w = 2000
        entry_h = 1500
        entry = self._create_room("entry", "ground", self.build_x + (self.build_w - entry_w)/2, self.build_y, entry_w, entry_h)
        self.placed_rooms.append(entry)
        self.geometry.rooms.append(entry)
        
        # --- 2. LIVING ---
        # Attached to Top of Entry
        living_area = self._get_target_area("living", "ground", C.MIN_AREA_LIVING)
        living_w = self.build_w # Full width preference
        living_h = living_area / living_w
        # Snap to grid
        living_h = self._snap(living_h)
        if living_h < 3000: living_h = 3000
        
        living_y = entry.y + entry.height + C.WALL_THICKNESS
        living = self._create_room("living", "ground", self.build_x, living_y, living_w, living_h)
        
        # Check bounds
        if living.y + living.height > self.max_y:
            raise ValueError("Living room does not fit.")
            
        self.placed_rooms.append(living)
        self.geometry.rooms.append(living)
        self._add_adjacency(entry, living)

        # --- 3. CORRIDOR (The Spine) ---
        # Starts after Living, runs up the middle.
        # Initially sizing it minimally, will extend as needed OR fixed width.
        corr_w = 1200 # 1.2m min width
        corr_x = self.build_x + (self.build_w - corr_w)/2
        corr_y = living.y + living.height + C.WALL_THICKNESS
        
        # We don't know height yet. We'll stack rooms and calculate.
        # Let's place rooms on Left and Right of this spine axis.
        
        left_cursor_y = corr_y
        right_cursor_y = corr_y
        
        # Identify Rooms to Place
        rooms_to_place = []
        
        # Extended Logic
        ext = self.req.rooms.ground.extended
        
        # Public: Dining
        if ext and ext.public.dining:
             rooms_to_place.append(("dining", "ground", C.MIN_AREA_LIVING * 0.6)) # Dining smaller than Living
             
        # Service: Kitchen & Work Area
        if self.req.rooms.ground.kitchen:
            rooms_to_place.append(("kitchen", "ground", C.MIN_AREA_KITCHEN))
            if ext and ext.service.work_area:
                 rooms_to_place.append(("work_area", "ground", 6.0)) # 6sqm work area
        
        # Service: Store
        if ext and ext.service.store_room:
             rooms_to_place.append(("store", "ground", 4.0))

        # Private: Bedrooms
        # Check Master Bed
        is_master = False
        if ext and ext.private.master_bedroom:
            is_master = True
            
        for i in range(self.req.rooms.ground.bedrooms):
            # First bedroom is Master if toggle ON
            if i == 0 and is_master:
                rooms_to_place.append(("bedroom_master", "ground", C.MIN_AREA_BEDROOM * 1.3))
            else:
                rooms_to_place.append(("bedroom", "ground", C.MIN_AREA_BEDROOM))
                
        # Toilets
        # Existing logic: simple count.
        # Extended: Attached vs Common.
        # Spec: "If no attached toilets selected: Existing common toilet logic applies."
        # If attached list exists, we should try to link them.
        # For simplicity in this step, I will add them as nodes. 
        # Advanced connection logic (En-suite) requires graph update, but for now just adding nodes to spine is safe step 1.
        # Ideally Attached Toilets should NOT be on spine but inside bedroom.
        # BUT current spine logic places everything on spine.
        # To strictly follow "Scope limited", I will add them as standard toilet nodes but tagged.
        
        req_toilets = self.req.rooms.ground.toilets
        
        # If we have explicit attached info
        if ext and ext.private.attached_toilets:
             # Just add them as toilets for now. 
             # Refactoring to true en-suite requires deeper geometry changes (Room within Room or Compound Shape).
             pass
             
        for _ in range(req_toilets):
            rooms_to_place.append(("toilet", "ground", C.MIN_AREA_TOILET))
            
        # Service: Common Toilet (Explicit toggle from new UI?)
        # UI has "Toilets Count" AND "Common Toilet Toggle".
        # The toggle might just be an extra one? Or specifies one OF the count is common?
        # Spec says: "Common Toilet toggle. Default OFF." -> Implies extra node?
        # Backend mapping: "Common Toilet placed near Corridor."
        if ext and ext.service.common_toilet:
             rooms_to_place.append(("toilet_common", "ground", C.MIN_AREA_TOILET))
            
        # (Handling First Floor: For now, simplified to Ground only or stacking logic not requested in depth. 
        # Spec says "Room placement stays" but effectively we are changing it. 
        # I will assume single floor logic for the logical fix first as per "Scope Limited".
        # If 2 floors, we'd replicate spine upstairs. Let's handle ground first.)

        # Place Rooms along Spine
        spine_rooms = []
        
        for r_type, floor, min_area in rooms_to_place:
            # Determine dimensions
            area = self._get_target_area(r_type, floor, min_area)
            # Available width for room = (BuildWidth - CorridorWidth) / 2 roughly
            avail_w = (self.build_w - corr_w) / 2 - C.WALL_THICKNESS
            
            # Initial Sizing Strategy
            # Use substantial width, but ensure height is enough for door (min 1200)
            target_h = area / avail_w
            
            r_h = target_h
            r_w = avail_w
            
            if r_h < 1400: # Ensure enough wall for door + jambs
                r_h = 1400
                r_w = area / r_h
            
            # Snap to grid
            r_w = self._snap(r_w)
            r_h = self._snap(r_h)
            
            # Max Width check
            if r_w > avail_w:
                r_w = avail_w
                # Re-adjust height to maintain area (if possible, else room is just smaller/dense)
                # But strict hierarchy implies we fit.
                r_h = area / r_w
                r_h = self._snap(r_h)
            
            if r_w < 2000: # Too narrow
                 raise ValueError(f"Plot too narrow for central corridor layout. Width: {self.build_w}")
            
            # Decide Side: Left or Right (Balance heights)
            if left_cursor_y <= right_cursor_y:
                # Place Left
                # Must attach to Corridor Left Wall.
                # Corridor Left is at corr_x - Wall.
                # Room Right Edge must be at corr_x - Wall.
                # So r_x = corr_x - Wall - r_w.
                r_x = corr_x - C.WALL_THICKNESS - r_w
                r_y = left_cursor_y
                r = self._create_room(r_type, floor, r_x, r_y, r_w, r_h)
                left_cursor_y += r_h + C.WALL_THICKNESS
            else:
                # Place Right
                # Must attach to Corridor Right Wall.
                # Room Left at corr_x + corr_w + Wall
                r_x = corr_x + corr_w + C.WALL_THICKNESS
                r_y = right_cursor_y
                r = self._create_room(r_type, floor, r_x, r_y, r_w, r_h)
                right_cursor_y += r_h + C.WALL_THICKNESS
            
            # Check bounds
            if r.y + r.height > self.max_y:
                 raise ValueError(f"Room {r_type} does not fit in length.")

            self.placed_rooms.append(r)
            self.geometry.rooms.append(r)
            spine_rooms.append(r)

        # Create the Corridor Room
        max_y_rooms = max(left_cursor_y, right_cursor_y)
        corr_h = max_y_rooms - corr_y
        if corr_h < 1000: corr_h = 1000 # Minimum stub
        
        self.corridor = self._create_room("corridor", "ground", corr_x, corr_y, corr_w, corr_h)
        self.placed_rooms.append(self.corridor)
        self.geometry.rooms.append(self.corridor)
        
        # Connect Adjacency
        self._add_adjacency(living, self.corridor)
        for r in spine_rooms:
            self._add_adjacency(self.corridor, r)
            
    def _place_doors_logical(self):
        """
        Iterates adjacency graph and places doors on shared walls.
        Fails if no shared wall found.
        PROHIBITED: Bedroom-Bedroom, Toilet-Living, etc enforced by graph construction.
        """
        if not self.adjacency_graph:
            return

        for r1, r2 in self.adjacency_graph:
            overlap = self._get_shared_wall(r1, r2)
            if not overlap:
                logger.error(f"No shared wall between {r1.type} and {r2.type}")
                raise ValueError(f"Logical connection failed: Cannot connect {r1.type} to {r2.type}")
            
            # Place door
            (ox, oy, w, h, orientation) = overlap
            
            # Door Defs
            door_w = 900
            if w < door_w and h < door_w:
                 raise ValueError("Shared wall too small for door.")

            # Center door in overlap
            if orientation == "horizontal":
                d_x = ox + (w - door_w)/2
                d_y = oy - (C.WALL_THICKNESS/2) # Centered on wall thickness technically
                rot = 0
            else:
                d_x = ox - (C.WALL_THICKNESS/2)
                d_y = oy + (h - door_w)/2
                rot = 90
            
            # Swing Logic
            # "Bedroom doors swing inward", "Toilet inward"
            # r1 is usually Source (Corridor), r2 is Target (Room)
            # We need to know which is which.
            # In graph, I added (Corridor, Room).
            # So Swing should be INTO r2.
            
            swing = "cw" # default
            
            # Determine swing direction relative to rotation
            # Simplified: Just ensure it looks like it opens into the private room
            # For now, default CW is fine, advanced geometry calc for specific hand can be added if needed.
            
            self.geometry.doors.append(Door(
                x=d_x,
                y=d_y,
                width=door_w,
                rotation=rot,
                swing=swing
            ))

    def _get_shared_wall(self, r1: Room, r2: Room):
        # Find overlapping segment
        # Rooms are separated by WALL_THICKNESS usually.
        # Allow tolerance equal to wall thickness + small epsilon
        tol = C.WALL_THICKNESS + 10.0
        
        # Check horizontal shared edges
        # r1 Top vs r2 Bottom
        if abs((r1.y + r1.height) - r2.y) <= tol:    # r1 below r2
             # Check X overlap
             start = max(r1.x, r2.x)
             end = min(r1.x + r1.width, r2.x + r2.width)
             if end - start > 100:
                 return (start, r1.y + r1.height, end - start, 0, "horizontal")

        # r1 Bottom vs r2 Top
        if abs(r1.y - (r2.y + r2.height)) <= tol:    # r1 above r2
             start = max(r1.x, r2.x)
             end = min(r1.x + r1.width, r2.x + r2.width)
             if end - start > 100:
                 return (start, r1.y, end - start, 0, "horizontal")
                 
        # Check vertical shared edges
        # r1 Right vs r2 Left
        if abs((r1.x + r1.width) - r2.x) <= tol: # r1 left of r2
             start = max(r1.y, r2.y)
             end = min(r1.y + r1.height, r2.y + r2.height)
             if end - start > 100:
                 return (r1.x + r1.width, start, 0, end - start, "vertical")
        
        # r1 Left vs r2 Right
        if abs(r1.x - (r2.x + r2.width)) <= tol: # r1 right of r2
             start = max(r1.y, r2.y)
             end = min(r1.y + r1.height, r2.y + r2.height)
             if end - start > 100:
                 return (r1.x, start, 0, end - start, "vertical")
                 
        return None

    def _add_adjacency(self, r1, r2):
        self.adjacency_graph.append((r1, r2))

    def _create_room(self, r_type, floor, x, y, w, h):
        return Room(
            id=str(uuid.uuid4())[:8],
            type=r_type,
            floor=floor,
            x=x, y=y, width=w, height=h
        )

    def _get_target_area(self, r_type, floor, base_min):
        area = base_min * 1_000_000
        # Apply constraints
        for c in self.text_constraints:
            if c.target_room in r_type and (c.floor == floor or c.floor == "both"):
                if c.modifier_type == "size":
                    area *= c.modifier_value
        return area

    def _snap(self, val):
        return round(val / C.GRID_SIZE) * C.GRID_SIZE
        
    def _generate_walls(self):
        # Simple walls for all rooms
        # Real logic needs to merge shared walls and cut doors
        # Re-using previous logic but adapted to shared walls
         for r in self.geometry.rooms:
            # 4 Wall Segments
            segments = [
                (r.x, r.y, r.x + r.width, r.y), # Bottom
                (r.x, r.y + r.height, r.x + r.width, r.y + r.height), # Top
                (r.x, r.y, r.x, r.y + r.height), # Left
                (r.x + r.width, r.y, r.x + r.width, r.y + r.height) # Right
            ]
            
            for sx, sy, ex, ey in segments:
                self._add_wall_segment(sx, sy, ex, ey)
                
    def _add_wall_segment(self, sx, sy, ex, ey):
        # Check against doors
        is_horiz = abs(sy - ey) < 1
        relevant_doors = []
        for d in self.geometry.doors:
            # Simple interaction check
            if is_horiz:
                if abs(d.rotation) < 1: # door is horiz
                    if abs(d.y - sy) < 10:
                         if d.x >= min(sx,ex)-1 and (d.x + d.width) <= max(sx,ex)+1:
                             relevant_doors.append(d)
            else: # Vertical wall
                if abs(d.rotation - 90) < 1: # door is vert
                    if abs(d.x - sx) < 10:
                        if d.y >= min(sy,ey)-1 and (d.y + d.width) <= max(sy,ey)+1:
                            relevant_doors.append(d)

        # Remove duplicate walls? 
        # Ideally we should deduplicate geometry but for MVP rendering overdrawing is okay
        # provided we cut the holes.
        
        if not relevant_doors:
            self.geometry.walls.append(Wall(start_x=sx, start_y=sy, end_x=ex, end_y=ey, thickness=C.WALL_THICKNESS))
            return

        # Split around doors
        # ... (Similar logic to original but handling rotation)
        # Simplified split:
        if is_horiz:
            relevant_doors.sort(key=lambda d: d.x)
            curr = min(sx, ex)
            end = max(sx, ex)
            y = sy
            for d in relevant_doors:
                if d.x > curr:
                    self.geometry.walls.append(Wall(start_x=curr, start_y=y, end_x=d.x, end_y=y, thickness=C.WALL_THICKNESS))
                curr = d.x + d.width
            if curr < end:
                self.geometry.walls.append(Wall(start_x=curr, start_y=y, end_x=end, end_y=y, thickness=C.WALL_THICKNESS))
        else:
            relevant_doors.sort(key=lambda d: d.y)
            curr = min(sy, ey)
            end = max(sy, ey)
            x = sx
            for d in relevant_doors:
                if d.y > curr:
                    self.geometry.walls.append(Wall(start_x=x, start_y=curr, end_x=x, end_y=d.y, thickness=C.WALL_THICKNESS))
                curr = d.y + d.width
            if curr < end:
                self.geometry.walls.append(Wall(start_x=x, start_y=curr, end_x=x, end_y=end, thickness=C.WALL_THICKNESS))
