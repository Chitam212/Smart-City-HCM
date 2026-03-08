#!/usr/bin/env python3
"""
Test script to verify fail-fast configuration behavior
"""
import sys
import os

# Set up minimal test environment without required vars
os.environ.pop('DB_SERVER', None)
os.environ.pop('DB_NAME', None)
os.environ.pop('DB_USER', None)
os.environ.pop('DB_PASSWORD', None)
os.environ.pop('SECRET_KEY', None)

print("Testing fail-fast configuration validation...")
print("Expected: Application should fail with clear error about missing env vars\n")

try:
    from app.core.config import settings
    print("❌ UNEXPECTED: Config loaded without required vars!")
    sys.exit(1)
except SystemExit as e:
    if e.code == 1:
        print("✅ SUCCESS: Config validation failed as expected (exit code 1)")
        sys.exit(0)
    else:
        raise
except Exception as e:
    print(f"❌ UNEXPECTED ERROR: {e}")
    sys.exit(1)
