"""
ML Smoke Test - Discover dependencies and test model loading

This script attempts to load each .pkl model file and determines
what packages/versions are required.
"""

import os
import sys
import pickle
from pathlib import Path

# Model directory
MODELS_DIR = Path(r"E:\Smart-Transport no node modules\Smart-Transport\smart-traffic-system\ml-pipeline\models\saved_models")

def print_header(msg):
    print("\n" + "=" * 70)
    print(f"  {msg}")
    print("=" * 70)

def check_package(name):
    """Check if package is installed and return version"""
    try:
        module = __import__(name)
        version = getattr(module, '__version__', 'unknown')
        return True, version
    except ImportError:
        return False, None

def load_pkl_safe(filepath):
    """Try to load a pkl file and report errors"""
    try:
        import joblib
        obj = joblib.load(filepath)
        return obj, None
    except Exception as e1:
        try:
            with open(filepath, 'rb') as f:
                obj = pickle.load(f)
            return obj, None
        except Exception as e2:
            return None, f"joblib: {e1}\npickle: {e2}"

def describe_object(obj, name):
    """Describe the loaded object"""
    print(f"\n  Object: {name}")
    print(f"  Type: {type(obj).__name__}")
    print(f"  Module: {type(obj).__module__}")
    
    if isinstance(obj, dict):
        print(f"  Keys ({len(obj)}): {list(obj.keys())[:5]}...")
    elif hasattr(obj, 'get_params'):
        print(f"  Params: {list(obj.get_params().keys())[:5]}...")
    elif hasattr(obj, 'feature_names_in_'):
        print(f"  Features: {len(obj.feature_names_in_)} features")

def test_xgboost_predict(model):
    """Test XGBoost prediction"""
    import numpy as np
    
    # Get number of features expected
    if hasattr(model, 'n_features_in_'):
        n_features = model.n_features_in_
    else:
        n_features = 20  # default guess
    
    X_test = np.random.rand(1, n_features)
    
    try:
        if hasattr(model, 'predict_proba'):
            result = model.predict_proba(X_test)
            print(f"  predict_proba shape: {result.shape}")
            print(f"  predict_proba sample: {result[0]}")
        else:
            result = model.predict(X_test)
            print(f"  predict result: {result}")
        return True
    except Exception as e:
        print(f"  Prediction error: {e}")
        return False

def test_lightgbm_predict(model):
    """Test LightGBM prediction"""
    import numpy as np
    
    if hasattr(model, 'n_features_in_'):
        n_features = model.n_features_in_
    elif hasattr(model, 'n_features_'):
        n_features = model.n_features_
    else:
        n_features = 20
    
    X_test = np.random.rand(1, n_features)
    
    try:
        result = model.predict(X_test)
        print(f"  predict result: {result}")
        return True
    except Exception as e:
        print(f"  Prediction error: {e}")
        return False

def test_prophet_forecast(models_dict):
    """Test Prophet forecast"""
    import pandas as pd
    import numpy as np
    
    if not isinstance(models_dict, dict):
        print(f"  Expected dict, got {type(models_dict)}")
        return False
    
    # Get first model
    first_key = list(models_dict.keys())[0]
    model = models_dict[first_key]
    print(f"  Testing model for segment: {first_key}")
    print(f"  Model type: {type(model)}")
    
    try:
        # Create future dataframe with required regressors
        future = model.make_future_dataframe(periods=24, freq='h')  # Use lowercase 'h'
        
        # Check if model has extra regressors
        if hasattr(model, 'extra_regressors') and model.extra_regressors:
            print(f"  Extra regressors: {list(model.extra_regressors.keys())}")
            # Add dummy values for regressors
            for regressor in model.extra_regressors.keys():
                future[regressor] = np.random.rand(len(future)) * 100
        
        forecast = model.predict(future)
        print(f"  Forecast columns: {list(forecast.columns)[:5]}")
        print(f"  Forecast rows: {len(forecast)}")
        return True
    except Exception as e:
        print(f"  Forecast error: {e}")
        return False

def test_scaler(scaler):
    """Test scaler transform"""
    import numpy as np
    
    if hasattr(scaler, 'n_features_in_'):
        n_features = scaler.n_features_in_
    else:
        n_features = 20
    
    X_test = np.random.rand(1, n_features)
    
    try:
        result = scaler.transform(X_test)
        print(f"  transform shape: {result.shape}")
        return True
    except Exception as e:
        print(f"  Transform error: {e}")
        return False

def main():
    print_header("ML SMOKE TEST - Dependency Discovery")
    
    # Check Python version
    print(f"\nPython: {sys.version}")
    print(f"Path: {sys.executable}")
    
    # Check required packages
    print_header("Package Status")
    packages = ['numpy', 'pandas', 'joblib', 'sklearn', 'xgboost', 'lightgbm', 'prophet']
    
    for pkg in packages:
        pkg_name = 'scikit-learn' if pkg == 'sklearn' else pkg
        installed, version = check_package(pkg)
        status = f"v{version}" if installed else "NOT INSTALLED"
        print(f"  {pkg_name:15s}: {status}")
    
    # Check model files
    print_header("Model Files")
    model_files = [
        'feature_columns.pkl',
        'scaler.pkl',
        'xgboost_congestion.pkl',
        'lightgbm_speed.pkl',
        'prophet_models.pkl'
    ]
    
    for f in model_files:
        path = MODELS_DIR / f
        exists = path.exists()
        size = path.stat().st_size / 1024 if exists else 0
        status = f"{size:.1f} KB" if exists else "MISSING"
        print(f"  {f:30s}: {status}")
    
    # Try loading each model
    print_header("Loading Models")
    
    results = {}
    
    # 1. Feature columns
    print("\n[1] feature_columns.pkl")
    obj, err = load_pkl_safe(MODELS_DIR / 'feature_columns.pkl')
    if obj is not None:
        describe_object(obj, 'feature_columns')
        if isinstance(obj, list):
            print(f"  Feature count: {len(obj)}")
            print(f"  Sample features: {obj[:5]}")
        results['feature_columns'] = True
    else:
        print(f"  ERROR: {err}")
        results['feature_columns'] = False
    
    # 2. Scaler
    print("\n[2] scaler.pkl")
    scaler, err = load_pkl_safe(MODELS_DIR / 'scaler.pkl')
    if scaler is not None:
        describe_object(scaler, 'scaler')
        results['scaler'] = test_scaler(scaler)
    else:
        print(f"  ERROR: {err}")
        results['scaler'] = False
    
    # 3. XGBoost
    print("\n[3] xgboost_congestion.pkl")
    xgb_model, err = load_pkl_safe(MODELS_DIR / 'xgboost_congestion.pkl')
    if xgb_model is not None:
        describe_object(xgb_model, 'xgboost_congestion')
        results['xgboost'] = test_xgboost_predict(xgb_model)
    else:
        print(f"  ERROR: {err}")
        results['xgboost'] = False
    
    # 4. LightGBM
    print("\n[4] lightgbm_speed.pkl")
    lgb_model, err = load_pkl_safe(MODELS_DIR / 'lightgbm_speed.pkl')
    if lgb_model is not None:
        describe_object(lgb_model, 'lightgbm_speed')
        results['lightgbm'] = test_lightgbm_predict(lgb_model)
    else:
        print(f"  ERROR: {err}")
        results['lightgbm'] = False
    
    # 5. Prophet
    print("\n[5] prophet_models.pkl")
    prophet_models, err = load_pkl_safe(MODELS_DIR / 'prophet_models.pkl')
    if prophet_models is not None:
        describe_object(prophet_models, 'prophet_models')
        results['prophet'] = test_prophet_forecast(prophet_models)
    else:
        print(f"  ERROR: {err}")
        results['prophet'] = False
    
    # Summary
    print_header("SUMMARY")
    all_pass = all(results.values())
    
    for name, passed in results.items():
        status = "PASS" if passed else "FAIL"
        print(f"  {name:20s}: {status}")
    
    print("\n" + "=" * 70)
    if all_pass:
        print("  ALL MODELS LOADED AND TESTED SUCCESSFULLY!")
    else:
        print("  SOME MODELS FAILED - Check errors above")
    print("=" * 70)
    
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
