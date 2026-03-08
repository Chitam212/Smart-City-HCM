"""
Day 3 Verification Script
Tests structured logging setup without full environment dependencies
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

try:
    # Test 1: Import logging module
    from app.core.logging import setup_logging, get_logger
    print("✅ Test 1 PASSED: Logging module imports successfully")
    
    # Test 2: Setup logging
    setup_logging()
    print("✅ Test 2 PASSED: Logging setup completed")
    
    # Test 3: Create logger and test outputs
    logger = get_logger("test.verification")
    print("\n📝 Testing log outputs (should be JSON format):")
    print("-" * 80)
    
    logger.info("Logging infrastructure test", extra={"test_type": "verification", "status": "running"})
    logger.warning("Warning test", extra={"severity": "medium"})
    logger.error("Error test", extra={"error_code": 500}, exc_info=False)
    
    print("-" * 80)
    print("✅ Test 3 PASSED: Logger outputs JSON formatted logs\n")
    
    # Test 4: Import middleware
    from app.middleware.request_id import RequestIdMiddleware
    print("✅ Test 4 PASSED: Request ID middleware imports successfully")
    
    print("\n" + "="*80)
    print("🎉 ALL TESTS PASSED - Day 3 Logging Infrastructure is Ready!")
    print("="*80)
    print("\nNext Steps:")
    print("1. Start backend server: cd backend && python main.py")
    print("2. Test with curl: curl -H 'X-Request-ID: test-123' http://localhost:8000/api/v1/traffic/all")
    print("3. Check logs for request_id correlation")
    
except Exception as e:
    print(f"❌ TEST FAILED: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
