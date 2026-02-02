export const generateBlueprint = async (data) => {
    // Transform frontend data to API schema only if needed, 
    // but we will try to match schema in state.

    // Schema expected:
    // { plot: {width, length}, floors: int, rooms: { ground: {bedrooms...}, first: {...} }, text_constraints: "" }

    try {
        const response = await fetch('/generate', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(data),
        });

        if (!response.ok) {
            const err = await response.json();
            throw new Error(err.detail || "Network response was not ok");
        }

        return await response.json();
    } catch (error) {
        console.error("API Error:", error);
        throw error;
    }
};
