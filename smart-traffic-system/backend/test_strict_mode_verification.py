"""
STRICT_REAL_MODE Verification Tests

Test the 3 required cases:
1. STRICT_REAL_MODE=true with missing models -> app refuses to start
2. STRICT_REAL_MODE=true with wrong DB config -> app refuses to start  
3. STRICT_REAL_MODE=true with DB ok + models ok -> app starts successfully
"""

import os
import sys
import subprocess
import shutil
from pathlib import Path

# Paths
BACKEND_DIR = Path(__file__).parent
ML_MODELS_DIR = BACKEND_DIR.parent / "ml-pipeline" / "models" / "saved_models"
BACKUP_DIR = BACKEND_DIR / "_backup_models"

def print_header(msg):
    print("\n" + "=" * 80)
    print(f"📋 {msg}")
    print("=" * 80)

def run_server_test(env_overrides: dict, expected_exit: int, description: str):
    """
    Run the backend with specific env vars and check exit code.
    """
    print(f"\n🔄 Running: {description}")
    print(f"   Expected exit code: {expected_exit}")
    
    # Build environment - inherit important env vars for packages
    env = os.environ.copy()  # Copy full environment to get all package paths
    env.update(env_overrides)
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"  # Handle unicode in model_loader.py
    
    cwd_str = str(BACKEND_DIR).replace("\\", "\\\\")
    ml_path_str = str(BACKEND_DIR.parent / "ml-pipeline").replace("\\", "\\\\")
    
    # Short test script that imports main (triggering startup)
    test_script = f'''
import sys
import os

# Set CWD
os.chdir(r"{cwd_str}")

# Add paths
sys.path.insert(0, r"{cwd_str}")
ml_path = r"{ml_path_str}"
sys.path.insert(0, ml_path)
sys.path.insert(0, os.path.join(ml_path, "models"))

try:
    import main
    print("SUCCESS: Server initialized")
    sys.exit(0)
except SystemExit as e:
    print(f"SYSEXIT: {{e.code}}")
    sys.exit(e.code if e.code is not None else 0)
except Exception as e:
    print(f"ERROR: {{type(e).__name__}}: {{e}}")
    sys.exit(99)
'''
    
    result = subprocess.run(
        [sys.executable, "-c", test_script],
        env=env,
        cwd=str(BACKEND_DIR),
        capture_output=True,
        text=True,
        timeout=60
    )
    
    print(f"\n   Exit code: {result.returncode}")
    
    # Show relevant output
    stdout_lines = result.stdout.split('\n') if result.stdout else []
    for line in stdout_lines[-15:]:
        if line.strip():
            print(f"   stdout: {line}")
    
    stderr_lines = result.stderr.split('\n') if result.stderr else []
    for line in stderr_lines[-10:]:
        if any(kw in line for kw in ["STRICT", "ERROR", "FAILED", "SUCCESS", "validation", "SYSEXIT"]):
            print(f"   stderr: {line}")
    
    # Check result
    if result.returncode == expected_exit:
        print(f"\n   ✅ PASS: Got expected exit code {expected_exit}")
        return True
    else:
        print(f"\n   ❌ FAIL: Expected {expected_exit}, got {result.returncode}")
        return False


def backup_models():
    """Temporarily move model files to backup"""
    if ML_MODELS_DIR.exists() and not BACKUP_DIR.exists():
        print(f"   Backing up models from {ML_MODELS_DIR} to {BACKUP_DIR}")
        shutil.move(str(ML_MODELS_DIR), str(BACKUP_DIR))
        ML_MODELS_DIR.mkdir(parents=True, exist_ok=True)
        # Keep .gitkeep
        (ML_MODELS_DIR / ".gitkeep").touch()
        return True
    return False


def restore_models():
    """Restore model files from backup"""
    if BACKUP_DIR.exists():
        print(f"   Restoring models from {BACKUP_DIR} to {ML_MODELS_DIR}")
        if ML_MODELS_DIR.exists():
            shutil.rmtree(str(ML_MODELS_DIR))
        shutil.move(str(BACKUP_DIR), str(ML_MODELS_DIR))
        return True
    return False


def main():
    print_header("STRICT_REAL_MODE VERIFICATION TESTS")
    
    results = {}
    
    # Base environment (copy from .env.local)
    base_env = {
        "DB_AUTH_MODE": "windows",
        "DB_SERVER": "localhost",
        "DB_NAME": "SmartTrafficDB",
        "DB_ENCRYPT": "yes",
        "DB_TRUST_SERVER_CERTIFICATE": "yes",
        "SECRET_KEY": "test-secret-key-for-verification-minimum-32-chars",
    }
    
    # ==========================================================================
    # Case 1: STRICT_REAL_MODE=true with missing models
    # ==========================================================================
    print_header("CASE 1: STRICT_REAL_MODE=true with MISSING ML MODELS")
    
    # Backup models first
    backed_up = backup_models()
    
    try:
        case1_env = {**base_env, "STRICT_REAL_MODE": "true"}
        results["case1_missing_models"] = run_server_test(
            case1_env,
            expected_exit=1,
            description="Missing ML models should fail startup"
        )
    finally:
        if backed_up:
            restore_models()
    
    # ==========================================================================
    # Case 2: STRICT_REAL_MODE=true with wrong DB config
    # ==========================================================================
    print_header("CASE 2: STRICT_REAL_MODE=true with WRONG DB CONFIG")
    
    case2_env = {
        **base_env,
        "STRICT_REAL_MODE": "true",
        "DB_SERVER": "nonexistent-server-12345",  # Wrong server
    }
    results["case2_wrong_db"] = run_server_test(
        case2_env,
        expected_exit=1,
        description="Wrong DB config should fail startup"
    )
    
    # ==========================================================================
    # Case 3: STRICT_REAL_MODE=true with DB ok + models ok
    # ==========================================================================
    print_header("CASE 3: STRICT_REAL_MODE=true with BOTH OK")
    
    case3_env = {**base_env, "STRICT_REAL_MODE": "true"}
    results["case3_both_ok"] = run_server_test(
        case3_env,
        expected_exit=0,
        description="Valid DB + models should start successfully"
    )
    
    # ==========================================================================
    # Case 4 (bonus): STRICT_REAL_MODE=false with missing models (should work)
    # ==========================================================================
    print_header("CASE 4 (BONUS): STRICT_REAL_MODE=false allows fallback")
    
    backed_up = backup_models()
    try:
        case4_env = {**base_env, "STRICT_REAL_MODE": "false"}
        results["case4_fallback_allowed"] = run_server_test(
            case4_env,
            expected_exit=0,
            description="STRICT_REAL_MODE=false allows missing models"
        )
    finally:
        if backed_up:
            restore_models()
    
    # ==========================================================================
    # Summary
    # ==========================================================================
    print_header("VERIFICATION SUMMARY")
    
    all_pass = all(results.values())
    
    for case, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"   {status}: {case}")
    
    print("\n" + "=" * 80)
    if all_pass:
        print("🎉 ALL VERIFICATION TESTS PASSED!")
    else:
        print("⚠️  SOME TESTS FAILED - Review output above")
    print("=" * 80)
    
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
