from backend.storage.models import GenerateRequest, FloorRequirements

def validate_input(request: GenerateRequest) -> list[str]:
    errors = []
    
    # 1. Plot Validation (Basic checks handled by Pydantic, adding logic here if needed)
    area = request.plot.width * request.plot.length
    if area < 48.0: # 6x8 min
        errors.append(f"Plot area too small: {area:.2f} sqm. Minimum 48 sqm.")

    # 2. Floor Logic
    if request.floors == 1 and request.rooms.first:
        if request.rooms.first.bedrooms > 0 or request.rooms.first.toilets > 0:
             errors.append("First floor rooms specified but only 1 floor selected.")

    # 3. Room Counts
    # Ground floor must have at least 1 living, 1 kitchen (implied? spec says 'Kitchen toggle')
    # Use request.rooms.ground.kitchen (bool)
    
    if request.rooms.ground.bedrooms == 0 and request.floors == 1:
        # Maybe studio? Spec says "Bedroom count >= 1" in "INPUT VALIDATION ENGINE" section 5.
        pass
        
    g_beds = request.rooms.ground.bedrooms
    if g_beds < 1 and request.floors == 1:
         errors.append("Must have at least one bedroom on ground floor for single story.")
         
    # Toilets
    # Spec: "Toilets >= 1 per floor if bedroom exists"
    if g_beds > 0 and request.rooms.ground.toilets < 1:
        errors.append("Ground floor must have at least 1 toilet if bedrooms exist.")
        
    if request.floors == 2 and request.rooms.first:
        f_beds = request.rooms.first.bedrooms
        if f_beds > 0 and request.rooms.first.toilets < 1:
             errors.append("First floor must have at least 1 toilet if bedrooms exist.")

    return errors
