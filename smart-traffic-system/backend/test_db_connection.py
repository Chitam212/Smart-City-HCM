"""
Database Connection Test Script
Tests Windows Authentication connection to SQL Server
"""

import sys
from pathlib import Path

# Add backend to path
backend_path = Path(__file__).parent
sys.path.insert(0, str(backend_path))

from app.core.config import settings
from app.core.database import engine
from sqlalchemy import text

print("=" * 80)
print("DATABASE CONNECTION TEST")
print("=" * 80)

print("\n1. Configuration Settings:")
print(f"   DB_AUTH_MODE: {settings.DB_AUTH_MODE}")
print(f"   DB_SERVER: {settings.DB_SERVER}")
print(f"   DB_NAME: {settings.DB_NAME}")
print(f"   DB_DRIVER: {settings.DB_DRIVER}")
print(f"   DB_ENCRYPT: {settings.DB_ENCRYPT}")
print(f"   DB_TRUST_SERVER_CERTIFICATE: {settings.DB_TRUST_SERVER_CERTIFICATE}")

print("\n2. Connection String:")
# Mask password if present
conn_str = settings.database_url
if settings.DB_AUTH_MODE == "sql" and settings.DB_PASSWORD:
    conn_str = conn_str.replace(settings.DB_PASSWORD, "***MASKED***")
print(f"   {conn_str}")

print("\n3. Testing Connection...")
try:
    with engine.connect() as connection:
        result = connection.execute(text("SELECT 1 AS test"))
        row = result.fetchone()
        print(f"   ✅ Connection successful! Test query returned: {row[0]}")
        
        # Get database version
        result = connection.execute(text("SELECT @@VERSION AS version"))
        version = result.fetchone()[0]
        print(f"\n4. SQL Server Version:")
        print(f"   {version.split('\\n')[0]}")
        
        # Count road segments
        try:
            result = connection.execute(text("SELECT COUNT(*) FROM RoadSegment"))
            count = result.fetchone()[0]
            print(f"\n5. Database Tables:")
            print(f"   ✅ RoadSegment table exists with {count} records")
        except Exception as e:
            print(f"\n5. Database Tables:")
            print(f"   ⚠️  Could not query RoadSegment: {e}")
        
        print("\n" + "=" * 80)
        print("✅ DATABASE CONNECTION TEST PASSED")
        print("=" * 80)
        
except Exception as e:
    print(f"   ❌ Connection failed!")
    print(f"\n   Error: {e}")
    print("\n" + "=" * 80)
    print("❌ DATABASE CONNECTION TEST FAILED")
    print("=" * 80)
    sys.exit(1)
