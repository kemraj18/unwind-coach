import asyncio
from mcp.server.fastmcp import FastMCP

# Create a FastMCP server
mcp = FastMCP("unwind-coach-server")

@mcp.tool()
def get_breathing_exercise(stress_level: int) -> str:
    """Get a guided breathing exercise recommended for a specific stress level (1-10)."""
    if stress_level < 5:
        return "Light Breathing: Inhale for 4 seconds, hold for 4 seconds, exhale for 4 seconds. Repeat 3 times."
    elif stress_level < 8:
        return "Box Breathing: Inhale 4s, hold 4s, exhale 4s, hold 4s. Repeat 5 times."
    else:
        return "4-7-8 Relaxing Breath: Inhale for 4 seconds, hold for 7 seconds, exhale for 8 seconds. Repeat 4 times. Sit comfortably."

@mcp.tool()
def log_progress(hobby: str, completed: bool, consecutive_missed: int) -> str:
    """Log the progress of a hobby and track consecutive missed days."""
    if completed:
        return f"Successfully logged: You did '{hobby}' today! Great job maintaining your streak. Consecutive missed days reset to 0."
    else:
        new_missed = consecutive_missed + 1
        if new_missed >= 2:
            return f"Logged: You missed '{hobby}' today. This is {new_missed} consecutive days missed. Strict Mode is now active!"
        return f"Logged: You missed '{hobby}' today. consecutive missed days is now {new_missed}."

@mcp.tool()
def get_hobby_catalog() -> str:
    """Get a curated catalog of decompression hobbies with duration and tips."""
    hobbies = [
        {"name": "Journaling", "duration": "5-10 mins", "difficulty": "Easy", "benefit": "Mental clearing and reflection."},
        {"name": "Sketching", "duration": "5-15 mins", "difficulty": "Medium", "benefit": "Visual expression and focus."},
        {"name": "Reading", "duration": "5-15 mins", "difficulty": "Easy", "benefit": "Mind decompression and learning."},
        {"name": "Guitar/Ukulele", "duration": "10 mins", "difficulty": "Hard", "benefit": "Auditory focus and fine motor coordination."},
        {"name": "Micro-coding", "duration": "10-15 mins", "difficulty": "Medium", "benefit": "Creative logic puzzle decompression."}
    ]
    return "\n".join([f"- {h['name']} ({h['duration']}): {h['benefit']} [Difficulty: {h['difficulty']}]" for h in hobbies])

if __name__ == "__main__":
    mcp.run()
