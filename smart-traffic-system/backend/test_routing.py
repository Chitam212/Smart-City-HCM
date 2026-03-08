import requests
import json
import time

# Wait for server to be ready
time.sleep(2)

# Test 1: LEGACY_COST_MODE=false
print("=" * 80)
print("TEST 1: LEGACY_COST_MODE=false (New Physics-Based Formula)")
print("=" * 80)

try:
    payload = {
        "origin": "segment_001",
        "destination": "segment_005"
    }
    response = requests.post(
        "http://127.0.0.1:8000/api/v1/routing/find-route",
        json=payload
    )
    print(f"Status: {response.status_code}")
    data = response.json()
    print(json.dumps(data, indent=2))
    
    # Save to file
    with open("test_legacy_off.json", "w") as f:
        json.dump(data, f, indent=2)
    
    if data.get("success"):
        print(f"\n✅ SUCCESS")
        print(f"Total Duration: {data.get('total_duration')} minutes")
        print(f"Total Distance: {data.get('total_distance')} km")
        if data.get("path") and len(data["path"]) > 0:
            print(f"\nFirst segment example:")
            first_segment = data["path"][0]
            print(f"  Segment: {first_segment.get('segment_id')}")
            print(f"  Distance: {first_segment.get('distance')} km")
            print(f"  Duration: {first_segment.get('duration')} min")
    else:
        print(f"\n❌ Route not found: {data.get('reason')}")
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
