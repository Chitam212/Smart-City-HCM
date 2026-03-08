"""
Startup Validation Module - STRICT_REAL_MODE enforcement

When STRICT_REAL_MODE=true, validates that:
1. Database is reachable and has data
2. ML models are loaded and functional

If either fails, application stops with clear error message.
"""

import sys
from pathlib import Path
from typing import Tuple, List, Dict, Any
from datetime import datetime

from app.core.logging import get_logger

logger = get_logger(__name__)


class StartupValidationError(Exception):
    """Raised when startup validation fails in STRICT_REAL_MODE"""
    pass


def print_error_banner(title: str, errors: List[str], fixes: List[str]) -> None:
    """Print a clear error banner with fixes"""
    print("\n" + "=" * 80)
    print(f"[X] STARTUP FAILED: {title}")
    print("=" * 80)
    
    print("\n[ERRORS]")
    for error in errors:
        print(f"   * {error}")
    
    print("\n[HOW TO FIX]")
    for i, fix in enumerate(fixes, 1):
        print(f"   {i}. {fix}")
    
    print("\n[ALTERNATIVE]")
    print("   Set STRICT_REAL_MODE=false in .env.local to allow fallback mode")
    print("   (Not recommended for production)")
    
    print("=" * 80 + "\n")


def validate_database_connection(settings) -> Tuple[bool, List[str]]:
    """
    Validate database connectivity and data presence.
    
    Performs:
    1. SELECT 1 - Basic connectivity check
    2. SELECT COUNT(*) FROM RoadSegment - Data sanity check
    
    Returns:
        Tuple of (success: bool, errors: List[str])
    """
    errors = []
    
    try:
        from sqlalchemy import create_engine, text
        
        logger.info("STRICT_REAL_MODE: Validating database connection...")
        
        # Create engine
        engine = create_engine(
            settings.database_url,
            echo=False,
            pool_pre_ping=True
        )
        
        with engine.connect() as conn:
            # Test 1: Basic connectivity
            result = conn.execute(text("SELECT 1 AS test"))
            row = result.fetchone()
            if row is None or row[0] != 1:
                errors.append("Database connectivity test failed (SELECT 1)")
                return False, errors
            
            logger.info("STRICT_REAL_MODE: Database connectivity OK")
            
            # Test 2: RoadSegment table exists and has data
            try:
                result = conn.execute(text("SELECT COUNT(*) FROM RoadSegment"))
                count = result.scalar()
                
                if count is None or count == 0:
                    errors.append(f"RoadSegment table is empty (found {count or 0} rows)")
                    errors.append("Database must have road segment data for routing to work")
                    return False, errors
                
                logger.info(
                    "STRICT_REAL_MODE: RoadSegment data OK",
                    extra={"segment_count": count}
                )
                
            except Exception as e:
                errors.append(f"RoadSegment table query failed: {str(e)}")
                errors.append("Ensure the RoadSegment table exists in the database")
                return False, errors
        
        return True, []
        
    except ImportError as e:
        errors.append(f"SQLAlchemy import failed: {str(e)}")
        errors.append("Install: pip install sqlalchemy pyodbc")
        return False, errors
        
    except Exception as e:
        errors.append(f"Database connection failed: {str(e)}")
        return False, errors


def validate_ml_models(settings) -> Tuple[bool, List[str], Any]:
    """
    Validate ML models are loaded and functional.
    
    Performs:
    1. Check model files exist
    2. Load all required models
    3. Run smoke prediction test
    
    Returns:
        Tuple of (success: bool, errors: List[str], predictor_instance or None)
    """
    errors = []
    predictor = None
    
    # ML pipeline paths - use config if available
    backend_path = Path(__file__).parent.parent.parent
    
    # Use SAVED_MODELS_DIR from settings if set
    if settings.SAVED_MODELS_DIR and Path(settings.SAVED_MODELS_DIR).is_absolute():
        models_dir = Path(settings.SAVED_MODELS_DIR)
    else:
        models_dir = backend_path / settings.SAVED_MODELS_DIR
    
    ml_pipeline_path = models_dir.parent.parent  # For model_loader.py import
    
    # Required model files
    required_models = [
        "xgboost_congestion.pkl",
        "lightgbm_speed.pkl",
        "prophet_models.pkl",
        "scaler.pkl",
        "feature_columns.pkl"
    ]
    
    logger.info("STRICT_REAL_MODE: Validating ML models...")
    
    # Check 1: Models directory exists
    if not models_dir.exists():
        errors.append(f"Models directory not found: {models_dir}")
        errors.append("Train models using Google Colab and download to saved_models/")
        return False, errors, None
    
    # Check 2: All required files exist
    missing_files = []
    for model_file in required_models:
        model_path = models_dir / model_file
        if not model_path.exists():
            missing_files.append(model_file)
    
    if missing_files:
        errors.append(f"Missing model files: {', '.join(missing_files)}")
        errors.append(f"Expected location: {models_dir}")
        return False, errors, None
    
    logger.info("STRICT_REAL_MODE: All model files present")
    
    # Check 3: Load models via TrafficPredictor
    try:
        # Add ML pipeline to path
        if str(ml_pipeline_path) not in sys.path:
            sys.path.insert(0, str(ml_pipeline_path))
        if str(ml_pipeline_path / "models") not in sys.path:
            sys.path.insert(0, str(ml_pipeline_path / "models"))
        
        from model_loader import TrafficPredictor
        
        predictor = TrafficPredictor(models_dir=str(models_dir))
        
        logger.info("STRICT_REAL_MODE: ML models loaded successfully")
        
    except ImportError as e:
        errors.append(f"TrafficPredictor import failed: {str(e)}")
        errors.append("Ensure ml-pipeline/models/model_loader.py exists")
        return False, errors, None
        
    except FileNotFoundError as e:
        errors.append(f"Model file not found during load: {str(e)}")
        return False, errors, None
        
    except Exception as e:
        errors.append(f"Model loading failed: {str(e)}")
        return False, errors, None
    
    # Check 4: Smoke prediction test
    try:
        test_features = {
            'Intensity': 5000,
            'Occupancy': 0.5,
            'hour': 12,
            'is_rush_hour': 0,
            'is_weekend': 0,
            'day_of_week': 2,
            'month': 6,
            'speed_lag_1': 30.0,
            'speed_lag_2': 30.0,
            'speed_lag_3': 30.0,
            'speed_baseline': 30.0,
            'MaximumAllowedSpeed': 40.0
        }
        
        result = predictor.predict(test_features)
        
        # Validate result has expected fields
        required_fields = ['predicted_speed', 'congestion_probability', 'status']
        missing_fields = [f for f in required_fields if f not in result]
        
        if missing_fields:
            errors.append(f"Smoke prediction missing fields: {missing_fields}")
            return False, errors, None
        
        # Validate result values are reasonable
        if not (0 <= result['predicted_speed'] <= 200):
            errors.append(f"Smoke prediction returned invalid speed: {result['predicted_speed']}")
            return False, errors, None
        
        if not (0 <= result['congestion_probability'] <= 1):
            errors.append(f"Smoke prediction returned invalid probability: {result['congestion_probability']}")
            return False, errors, None
        
        logger.info(
            "STRICT_REAL_MODE: Smoke prediction successful",
            extra={
                "test_speed": result['predicted_speed'],
                "test_congestion": result['congestion_probability']
            }
        )
        
        return True, [], predictor
        
    except Exception as e:
        errors.append(f"Smoke prediction failed: {str(e)}")
        return False, errors, None


def run_startup_validation(settings) -> Dict[str, Any]:
    """
    Run all startup validations when STRICT_REAL_MODE=true.
    
    Returns dict with validation results:
    {
        'success': bool,
        'db_ok': bool,
        'ml_ok': bool,
        'predictor': TrafficPredictor instance or None,
        'errors': List[str]
    }
    """
    results = {
        'success': False,
        'db_ok': False,
        'ml_ok': False,
        'predictor': None,
        'errors': []
    }
    
    if not settings.STRICT_REAL_MODE:
        # Non-strict mode - skip validation
        results['success'] = True
        logger.info("STRICT_REAL_MODE=false, skipping startup validation")
        return results
    
    print("\n" + "=" * 80)
    print("[*] STRICT_REAL_MODE ENABLED - Validating all dependencies...")
    print("=" * 80 + "\n")
    
    all_errors = []
    db_fixes = []
    ml_fixes = []
    
    # Validate Database
    db_ok, db_errors = validate_database_connection(settings)
    results['db_ok'] = db_ok
    
    if not db_ok:
        all_errors.extend(db_errors)
        db_fixes = [
            "Check .env.local has correct DB_SERVER, DB_NAME",
            "For Windows Auth: set DB_AUTH_MODE=windows",
            "For SQL Auth: set DB_AUTH_MODE=sql, DB_USER, DB_PASSWORD",
            "Ensure SQL Server is running and accessible",
            "Verify the SmartTrafficDB database exists with RoadSegment table"
        ]
    
    # Validate ML Models
    ml_ok, ml_errors, predictor = validate_ml_models(settings)
    results['ml_ok'] = ml_ok
    results['predictor'] = predictor
    
    if not ml_ok:
        all_errors.extend(ml_errors)
        ml_fixes = [
            "Train models using the Google Colab notebook",
            "Download trained .pkl files to: ml-pipeline/models/saved_models/",
            "Required files: xgboost_congestion.pkl, lightgbm_speed.pkl, prophet_models.pkl, scaler.pkl, feature_columns.pkl",
            "Ensure model_loader.py TrafficPredictor class is available"
        ]
    
    results['errors'] = all_errors
    
    # Overall success
    if db_ok and ml_ok:
        results['success'] = True
        print("\n" + "=" * 80)
        print("[OK] STRICT_REAL_MODE: All validations passed!")
        print("=" * 80)
        print("   [+] Database: Connected and has data")
        print("   [+] ML Models: Loaded and functional")
        print("=" * 80 + "\n")
        
        logger.info("STRICT_REAL_MODE: All startup validations passed")
        return results
    
    # Failed - print error banner
    all_fixes = []
    if not db_ok:
        all_fixes.extend(["[DATABASE]"] + db_fixes)
    if not ml_ok:
        all_fixes.extend(["[ML MODELS]"] + ml_fixes)
    
    print_error_banner(
        title="STRICT_REAL_MODE Requirements Not Met",
        errors=all_errors,
        fixes=all_fixes
    )
    
    logger.error(
        "STRICT_REAL_MODE: Startup validation failed",
        extra={
            "db_ok": db_ok,
            "ml_ok": ml_ok,
            "errors": all_errors
        }
    )
    
    return results


def enforce_strict_mode_or_exit(settings) -> Dict[str, Any]:
    """
    Enforce STRICT_REAL_MODE validation and exit if failed.
    
    Call this at application startup.
    Returns validation results if successful.
    Exits with code 1 if validation fails.
    """
    results = run_startup_validation(settings)
    
    if not results['success'] and settings.STRICT_REAL_MODE:
        print("\n[!] Application cannot start with STRICT_REAL_MODE=true")
        print("   Fix the issues above or set STRICT_REAL_MODE=false\n")
        sys.exit(1)
    
    return results
