"""
Quick DB Query to see actual segment IDs
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from app.core.database import engine
from sqlalchemy import text

with engine.connect() as conn:
    result = conn.execute(text("SELECT id, roadName, name, maximumAllowedSpeed FROM RoadSegment ORDER BY id"))
    segments = result.fetchall()
    
    print(f"Total segments in database: {len(segments)}\n")
    print("Segment IDs:")
    for seg in segments:
        print(f"  - {seg[0]}: {seg[1] or seg[2] or 'Unnamed'} (max speed: {seg[3] or 40} km/h)")
