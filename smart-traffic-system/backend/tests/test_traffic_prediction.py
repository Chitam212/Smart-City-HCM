"""
Unit tests for TrafficPredictionService

Tests ML prediction service behavior when models are unavailable.
Verifies graceful degradation and warning logs.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
import logging
from app.services.traffic_prediction_service import TrafficPredictionService


class TestTrafficPredictionServiceUnavailable:
    """
    Test TrafficPredictionService when ML models are not available.
    
    This simulates production scenarios where model files are missing
    or model loading fails. Service should degrade gracefully with warnings.
    """
    
    def test_service_initialization_without_models(self):
        """Test service can initialize even without ML models"""
        # Create a new instance (singleton pattern)
        service = TrafficPredictionService()
        
        # Should initialize without crashing
        assert service is not None
        assert isinstance(service, TrafficPredictionService)
    
    def test_is_ready_returns_false_when_models_missing(self):
        """Test is_ready() returns False when models are unavailable"""
        service = TrafficPredictionService()
        
        # Force predictor to None (simulate missing models)
        service._predictor = None
        
        # Should return False
        assert service.is_ready() is False
    
    def test_predict_with_missing_models_returns_fallback(self):
        """
        Test predict() returns fallback data when models unavailable.
        
        Service should not crash - it should return a response with
        a warning indicator that ML predictions are unavailable.
        """
        service = TrafficPredictionService()
        service._predictor = None  # Simulate missing models
        
        # Sample features (doesn't matter since models are missing)
        features = {
            "hour": 14,
            "day_of_week": 2,
            "is_rush_hour": 0,
            "historical_avg_speed": 35.0
        }
        
        # Call predict
        result = service.predict(features, model_type="ensemble")
        
        # Should return a dict (not crash)
        assert isinstance(result, dict)
        
        # Should have expected fallback structure
        assert "predicted_speed" in result
        assert "congestion_probability" in result
        assert "congestion_status" in result
        
        # Fallback values should be present
        assert result["predicted_speed"] > 0  # Should have some default speed
        
        # Optional: Check for warning indicator
        # Some implementations may have a 'model_available' or 'is_fallback' field
        if "model_available" in result:
            assert result["model_available"] is False
    
    def test_predict_deterministic_fallback(self):
        """
        Test that fallback predictions are deterministic.
        
        Multiple calls with same features should return same fallback.
        Note: timestamp field may vary, so we check other fields.
        """
        service = TrafficPredictionService()
        service._predictor = None
        
        features = {
            "hour": 9,
            "day_of_week": 1,
            "is_rush_hour": 1
        }
        
        # Call predict multiple times
        result1 = service.predict(features)
        result2 = service.predict(features)
        result3 = service.predict(features)
        
        # Core prediction fields should be identical (excluding timestamp)
        for key in ["predicted_speed", "congestion_probability", "congestion_status"]:
            assert result1[key] == result2[key] == result3[key], \
                f"Field {key} should be deterministic"
    
    @patch('app.services.traffic_prediction_service.logger')
    def test_warning_logged_when_models_unavailable(self, mock_logger):
        """
        Test that a WARNING is logged when models are unavailable.
        
        This verifies observability - operators should see warnings
        in logs when ML predictions are degraded.
        """
        # Reset singleton to force re-initialization
        TrafficPredictionService._instance = None
        TrafficPredictionService._predictor = None
        
        # Mock the ML_AVAILABLE flag to False
        with patch('app.services.traffic_prediction_service.ML_AVAILABLE', False):
            service = TrafficPredictionService()
        
        # Check that warning was logged during initialization
        # Logger should have been called with warning about unavailable models
        warning_calls = [
            call for call in mock_logger.warning.call_args_list
            if 'TrafficPredictor' in str(call) or 'not available' in str(call).lower()
        ]
        
        # At least one warning should have been logged
        assert len(warning_calls) > 0, "Expected warning log when models unavailable"


class TestTrafficPredictionServiceStability:
    """
    Test that TrafficPredictionService operations are stable.
    
    These tests verify the service doesn't crash under various conditions.
    """
    
    def test_singleton_pattern(self):
        """Test that service follows singleton pattern"""
        service1 = TrafficPredictionService()
        service2 = TrafficPredictionService()
        
        # Both should be the same instance
        assert service1 is service2
    
    def test_predict_with_empty_features(self):
        """Test predict doesn't crash with empty features"""
        service = TrafficPredictionService()
        service._predictor = None  # Force fallback mode
        
        # Call with minimal/empty features
        result = service.predict({})
        
        # Should return a dict (not crash)
        assert isinstance(result, dict)
        assert "predicted_speed" in result
    
    def test_predict_with_various_model_types(self):
        """Test predict accepts different model type parameters"""
        service = TrafficPredictionService()
        service._predictor = None
        
        features = {"hour": 10}
        
        # Test with different model types
        model_types = ["ensemble", "xgboost", "lightgbm", "prophet"]
        
        for model_type in model_types:
            result = service.predict(features, model_type=model_type)
            
            # Should not crash for any model type
            assert isinstance(result, dict)
            assert "predicted_speed" in result


class TestTrafficPredictionServiceResponseStructure:
    """
    Test the structure of prediction responses.
    
    Verifies that responses have expected fields for API compatibility.
    """
    
    def test_fallback_response_has_required_fields(self):
        """Test fallback response contains all required fields"""
        service = TrafficPredictionService()
        service._predictor = None
        
        features = {
            "hour": 15,
            "day_of_week": 3,
            "is_rush_hour": 0
        }
        
        result = service.predict(features)
        
        # Required fields for API compatibility
        required_fields = [
            "predicted_speed",
            "congestion_probability",
            "congestion_status"
        ]
        
        for field in required_fields:
            assert field in result, f"Missing required field: {field}"
    
    def test_congestion_status_is_valid(self):
        """Test that congestion_status is a valid enum value"""
        service = TrafficPredictionService()
        service._predictor = None
        
        result = service.predict({"hour": 8})
        
        # Valid congestion statuses
        valid_statuses = [
            "FREE_FLOW",
            "MODERATE",
            "HEAVY_CONGESTION",
            "UNKNOWN"
        ]
        
        assert result["congestion_status"] in valid_statuses
    
    def test_predicted_speed_is_numeric(self):
        """Test that predicted_speed is a valid number"""
        service = TrafficPredictionService()
        service._predictor = None
        
        result = service.predict({"hour": 12})
        
        # Should be a number (int or float)
        assert isinstance(result["predicted_speed"], (int, float))
        
        # Should be positive
        assert result["predicted_speed"] > 0
    
    def test_congestion_probability_is_valid(self):
        """Test that congestion_probability is between 0 and 1"""
        service = TrafficPredictionService()
        service._predictor = None
        
        result = service.predict({"hour": 18})
        
        # Should be numeric
        assert isinstance(result["congestion_probability"], (int, float))
        
        # Should be in range [0, 1]
        assert 0.0 <= result["congestion_probability"] <= 1.0


class TestMLFallbackWarning:
    """
    Test that ML fallback includes proper warning field and logging.
    
    Task A requirement: ML failure must return HTTP 200 with warning field.
    """
    
    def test_fallback_includes_warning_field(self):
        """Test that fallback prediction includes 'warning' field"""
        service = TrafficPredictionService()
        service._predictor = None  # Force fallback mode
        
        result = service.predict({"hour": 14, "is_rush_hour": 0})
        
        # Must have warning field
        assert "warning" in result, "Fallback prediction must include 'warning' field"
        assert result["warning"] is not None
        assert len(result["warning"]) > 0
        
        # Warning should mention ML unavailable
        assert "ML unavailable" in result["warning"] or "fallback" in result["warning"].lower()
    
    def test_fallback_warning_includes_reason(self):
        """Test that warning message includes a reason"""
        service = TrafficPredictionService()
        service._predictor = None
        
        result = service.predict({"hour": 14})
        
        # Warning should contain reason information
        assert "Reason:" in result["warning"] or "reason" in result["warning"].lower()
    
    def test_fallback_returns_valid_prediction_with_warning(self):
        """Test that even with warning, prediction data is valid"""
        service = TrafficPredictionService()
        service._predictor = None
        
        result = service.predict({"hour": 8, "is_rush_hour": 1})
        
        # Should have both warning AND valid prediction
        assert "warning" in result
        assert "predicted_speed" in result
        assert result["predicted_speed"] > 0
        assert "congestion_status" in result
        assert result["congestion_status"] in ["FREE_FLOW", "MODERATE", "HEAVY_CONGESTION"]
