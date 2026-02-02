import re
from typing import List, Dict, Optional
from pydantic import BaseModel

class ParsedConstraint(BaseModel):
    target_room: str  # bedroom, kitchen, living, garden
    floor: str        # ground, first, both
    modifier_type: str # size, existence
    modifier_value: float # e.g. 1.10 for +10%
    instruction_raw: str

def parse_text_constraints(text: str) -> List[ParsedConstraint]:
    if not text:
        return []

    constraints = []
    # Tokenize by newlines or comma
    lines = re.split(r'[,\n]', text)
    
    for line in lines:
        line = line.strip().lower()
        if not line:
            continue
            
        constraint = parse_single_line(line)
        if constraint:
            constraints.append(constraint)
            
    return constraints

def parse_single_line(line: str) -> Optional[ParsedConstraint]:
    # Keywords
    rooms = {
        "bedroom": "bedroom", "kitchen": "kitchen", "living": "living", 
        "toilet": "toilet", "bath": "toilet", "garden": "garden", "hall": "living"
    }
    floors = {"ground": "ground", "first": "first", "second": "first", "upper": "first"}
    modifiers = {
        "larger": 1.10, "big": 1.10, "increase": 1.10,
        "smaller": 0.90, "small": 0.90, "reduce": 0.90,
        "width": "dimension_override", # Special handling for exact dimension
        "length": "dimension_override"
    }
    
    # 1. Identify Room
    target_room = None
    for key, val in rooms.items():
        if key in line:
            target_room = val
            break
            
    if not target_room:
        return None # Invalid instruction, ignore or strictly error? 
                    # Spec says: "If text cannot be converted... Show error."
                    # For now we return None, caller handles empty list or separate error logic.

    # 2. Identify Floor
    target_floor = "ground" # Default? Or "both"? Spec doesn't strictly say default.
                            # "larger bedroom ground floor" -> valid.
                            # "larger bedroom" -> maybe all bedrooms?
    for key, val in floors.items():
        if key in line:
            target_floor = val
            break
            
    # 3. Identify Modifier
    mod_value = 1.0
    mod_type = "size"
    
    matched_mod = False
    for key, val in modifiers.items():
        if key in line:
            if val == "dimension_override":
                mod_type = "dimension"
                # Parse number
                nums = re.findall(r'\d+', line)
                if nums:
                    mod_value = float(nums[0]) # e.g. 4200
                matched_mod = True
            else:
                mod_value = val
                matched_mod = True
            break
            
    if "yes" in line or "add" in line:
        mod_type = "existence"
        mod_value = 1.0
        matched_mod = True
        
    if not matched_mod:
        return None # No actionable modifier found
        
    return ParsedConstraint(
        target_room=target_room,
        floor=target_floor,
        modifier_type=mod_type,
        modifier_value=mod_value,
        instruction_raw=line
    )
