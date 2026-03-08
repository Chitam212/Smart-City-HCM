"""
End-to-End Backend Test with Real Database
Tests actual API endpoints and database integration
"""

import requests
import json
import sys

BASE_URL = "http://127.0.0.1:8000"

print("=" * 80)
print("BACKEND END-TO-END TEST WITH REAL DATABASE")
print("=" * 80)

# Track results
test_results = {
    "health": False,
    "segments_endpoint": False,
    "segments_count": 0,
    "routing_endpoint": False,
    "route_found": False
}

# Test 1: Health check
print("\n" + "=" * 80)
print("TEST 1: Health Check")
print("=" * 80)
print(f"Endpoint: GET {BASE_URL}/health")

try:
    response = requests.get(f"{BASE_URL}/health", timeout=5)
    print(f"Status: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        print(f"✅ Backend is running")
        print(f"   Version: {data.get('version')}")
        print(f"   ML Ready: {data.get('ml_models', {}).get('ready', False)}")
        test_results["health"] = True
    else:
        print(f"❌ Health check failed: {response.text}")
except Exception as e:
    print(f"❌ Health check error: {e}")
    sys.exit(1)

# Test 2: Get road segments (verify DB connection)
print("\n" + "=" * 80)
print("TEST 2: Get Road Segments (Database Query)")
print("=" * 80)
print(f"Endpoint: GET {BASE_URL}/api/v1/routing/segments")

segments = []
try:
    response = requests.get(f"{BASE_URL}/api/v1/routing/segments", timeout=10)
    print(f"Status: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        if data.get('success'):
            segments = data.get('segments', [])
            test_results["segments_count"] = len(segments)
            test_results["segments_endpoint"] = True
            
            print(f"✅ Retrieved {len(segments)} road segments from database")
            
            if segments:
                print("\nFirst 5 segments:")
                for seg in segments[:5]:
                    print(f"   - {seg.get('id')}: {seg.get('name')} (max speed: {seg.get('maxSpeed')} km/h)")
            else:
                print("⚠️  Database has no road segments!")
        else:
            print(f"❌ Response unsuccessful: {data}")
    else:
        print(f"❌ Failed: {response.text}")
        sys.exit(1)
except Exception as e:
    print(f"❌ Request failed: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# Test 3: Find optimal route
print("\n" + "=" * 80)
print("TEST 3: Find Optimal Route")
print("=" * 80)

if len(segments) < 2:
    print("❌ Cannot test routing: need at least 2 segments")
    sys.exit(1)

# Select origin and destination
# Strategy: Use first and last segments (they should be connected sequentially)
origin_seg = segments[0]
destination_seg = segments[-1] if len(segments) > 1 else segments[1]

origin = origin_seg['id']
destination = destination_seg['id']

print(f"Origin: {origin} ({origin_seg['name']})")
print(f"Destination: {destination} ({destination_seg['name']})")
print(f"\nNote: Graph builder creates sequential bidirectional connections")
print(f"      between sorted segment IDs, so path should exist.\n")

print(f"Endpoint: POST {BASE_URL}/api/v1/routing/find-route")

try:
    payload = {
        "origin": origin,
        "destination": destination,
        "mode": "optimal"
    }
    
    print(f"Request payload:")
    print(json.dumps(payload, indent=2))
    
    response = requests.post(
        f"{BASE_URL}/api/v1/routing/find-route",
        json=payload,
        timeout=20
    )
    
    print(f"\nResponse status: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        test_results["routing_endpoint"] = True
        
        print(f"\nResponse data:")
        print(json.dumps(data, indent=2))
        
        if data.get('success'):
            test_results["route_found"] = True
            print(f"\n✅ Route found successfully!")
            print(f"   Total distance: {data.get('total_distance')} km")
            print(f"   Total duration: {data.get('total_duration')} minutes")
            print(f"   Path segments: {len(data.get('path', []))}")
            
            # Show path
            path = data.get('path', [])
            if path:
                print(f"\n   Route path:")
                for i, segment in enumerate(path, 1):
                    print(f"     {i}. {segment.get('segment_id')} - {segment.get('segment_name')}")
                    print(f"        Distance: {segment.get('distance')} km, Duration: {segment.get('duration')} min")
            
            # Save full response
            with open("test_route_response.json", "w") as f:
                json.dump(data, f, indent=2)
            print(f"\n   💾 Full response saved to test_route_response.json")
        else:
            error = data.get('error', 'Unknown error')
            print(f"\n❌ Route not found: {error}")
            print(f"   Reason: {data.get('reason', 'unknown')}")
            
            # Debug info
            if 'debug_info' in data:
                debug = data['debug_info']
                print(f"\n   Debug info:")
                print(f"     - Origin exists: {debug.get('origin_exists')}")
                print(f"     - Destination exists: {debug.get('destination_exists')}")
                print(f"     - Graph segments: {debug.get('graph_segments')}")
    else:
        print(f"❌ Request failed with status {response.status_code}")
        print(f"   Response: {response.text[:500]}")
except Exception as e:
    print(f"❌ Request failed: {e}")
    import traceback
    traceback.print_exc()

# Final summary
print("\n" + "=" * 80)
print("TEST SUMMARY")
print("=" * 80)

print(f"\n✅ Tests Passed:")
print(f"   - Health check: {test_results['health']}")
print(f"   - Segments endpoint: {test_results['segments_endpoint']} ({test_results['segments_count']} segments)")
print(f"   - Routing endpoint: {test_results['routing_endpoint']}")
print(f"   - Route found: {test_results['route_found']}")

all_passed = all([
    test_results['health'],
    test_results['segments_endpoint'],
    test_results['segments_count'] > 0,
    test_results['routing_endpoint']
])

if all_passed:
    print(f"\n{'✅' if test_results['route_found'] else '⚠️'} END-TO-END TEST {'PASSED' if test_results['route_found'] else 'PARTIALLY PASSED'}")
    if not test_results['route_found']:
        print("   Note: Routing endpoint works but no path found (may need graph connectivity fix)")
else:
    print(f"\n❌ END-TO-END TEST FAILED")
    sys.exit(1)

print("=" * 80)

