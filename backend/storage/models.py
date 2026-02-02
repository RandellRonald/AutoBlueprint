from pydantic import BaseModel, Field
from typing import List, Optional, Literal, Dict

# --- API REQUEST MODELS ---

class Plot(BaseModel):
    width: float = Field(..., ge=6.0, description="Width in meters")
    length: float = Field(..., ge=8.0, description="Length in meters")

class PublicAreas(BaseModel):
    living: bool = True
    living_size: str = "medium" # small, medium, large
    dining: bool = False
    hall: bool = False

class PrivateAreas(BaseModel):
    master_bedroom: bool = False
    # List of bools, one per bedroom. 
    # Frontend sends [True, False] meaning Bed1 has attached, Bed2 doesn't.
    attached_toilets: List[bool] = [] 

class ServiceAreas(BaseModel):
    work_area: bool = False
    store_room: bool = False
    common_toilet: bool = False

class Circulation(BaseModel):
    corridor_type: str = "minimal" # minimal, full
    lobby: bool = False

class ExternalFeatures(BaseModel):
    sit_out: bool = False
    balcony: bool = False
    garden: bool = False

class ExtendedFloor(BaseModel):
    public: PublicAreas = PublicAreas()
    private: PrivateAreas = PrivateAreas()
    service: ServiceAreas = ServiceAreas()
    circulation: Circulation = Circulation()
    external: ExternalFeatures = ExternalFeatures()

class FloorRequirements(BaseModel):
    bedrooms: int = Field(0, ge=0)
    toilets: int = Field(0, ge=0)
    kitchen: bool = False
    parking: bool = False # Usually ground only, but flexible in schema
    garden: bool = False  # Usually ground or terrace
    # Extended Inputs (Optional)
    extended: Optional[ExtendedFloor] = None

class RoomRequirements(BaseModel):
    ground: FloorRequirements
    first: Optional[FloorRequirements] = None

class GenerateRequest(BaseModel):
    plot: Plot
    floors: int = Field(..., ge=1, le=2)
    rooms: RoomRequirements
    text_constraints: Optional[str] = ""

# --- GEOMETRY DATA STRUCTURES ---

class Room(BaseModel):
    id: str
    type: str # bedroom, kitchen, living, toilet, corridor, stair
    floor: str # ground, first
    x: float
    y: float
    width: float
    height: float

class Wall(BaseModel):
    start_x: float
    start_y: float
    end_x: float
    end_y: float
    thickness: float

class Door(BaseModel):
    wall_id: Optional[str] = None
    x: float
    y: float
    width: float
    rotation: float = 0.0
    swing: str = "cw" # cw (clockwise) or ccw (counter-clockwise)

class Window(BaseModel):
    wall_id: Optional[str] = None
    x: float
    y: float
    width: float
    rotation: float = 0.0

class GeometryData(BaseModel):
    rooms: List[Room] = []
    walls: List[Wall] = []
    doors: List[Door] = []
    windows: List[Window] = []

# --- API RESPONSE MODELS ---

class GenerateResponse(BaseModel):
    svg: str = ""
    geometry: GeometryData
    errors: List[str] = []
