"""
Unit tests for FeatureEngineeringService

Tests feature engineering with mocked database to avoid 
production database dependencies.

NOTE: The FeatureEngineeringService uses SQLAlchemy ORM queries which 
are difficult to mock without patching the model. Instead, we focus on
testing pure functions and edge cases where possible.
"""

import pytest
from unittest.mock import Mock, MagicMock, patch
import pandas as pd
import numpy as np
from datetime import datetime


class TestFeatureEngineeringServiceInit:
    """Test FeatureEngineeringService initialization"""
    
    def test_init_with_mock_db(self):
        """Test service can be initialized with mocked database"""
        from app.services.feature_engineering_service import FeatureEngineeringService
        
        mock_db = Mock()
        service = FeatureEngineeringService(mock_db)
        
        assert service is not None
        assert service.db == mock_db


class TestGetSegmentInfoWithPatch:
    """Test get_segment_info method with patched model"""
    
    def test_get_segment_info_found(self):
        """Test getting info for existing segment"""
        with patch('app.services.feature_engineering_service.RoadSegment') as MockRoadSegment:
            from app.services.feature_engineering_service import FeatureEngineeringService
            
            mock_db = Mock()
            
            # Create mock segment
            mock_segment = Mock()
            mock_segment.id = "seg_001"
            mock_segment.roadName = "Test Street"
            mock_segment.name = "Alt Name"
            mock_segment.totalLaneNumber = 3
            mock_segment.maximumAllowedSpeed = 50.0
            mock_segment.roadClass = "Primary"
            
            # Configure query chain to return mock segment
            mock_db.query.return_value.filter.return_value.first.return_value = mock_segment
            
            service = FeatureEngineeringService(mock_db)
            result = service.get_segment_info("seg_001")
            
            assert result is not None
            assert result['segment_id'] == "seg_001"
            assert result['name'] == "Test Street"
            assert result['total_lanes'] == 3
            assert result['max_speed'] == 50.0
            assert result['road_class'] == "Primary"
    
    def test_get_segment_info_not_found(self):
        """Test getting info for non-existent segment returns None"""
        with patch('app.services.feature_engineering_service.RoadSegment') as MockRoadSegment:
            from app.services.feature_engineering_service import FeatureEngineeringService
            
            mock_db = Mock()
            mock_db.query.return_value.filter.return_value.first.return_value = None
            
            service = FeatureEngineeringService(mock_db)
            result = service.get_segment_info("nonexistent")
            
            assert result is None
    
    def test_get_segment_info_fallback_name(self):
        """Test name fallback when roadName is None"""
        with patch('app.services.feature_engineering_service.RoadSegment') as MockRoadSegment:
            from app.services.feature_engineering_service import FeatureEngineeringService
            
            mock_db = Mock()
            
            mock_segment = Mock()
            mock_segment.id = "seg_002"
            mock_segment.roadName = None
            mock_segment.name = "Fallback Name"
            mock_segment.totalLaneNumber = None
            mock_segment.maximumAllowedSpeed = None
            mock_segment.roadClass = None
            
            mock_db.query.return_value.filter.return_value.first.return_value = mock_segment
            
            service = FeatureEngineeringService(mock_db)
            result = service.get_segment_info("seg_002")
            
            assert result['name'] == "Fallback Name"
            assert result['total_lanes'] == 2  # Default
            assert result['max_speed'] == 40.0  # Default
            assert result['road_class'] == 'Secondary'  # Default


class TestEngineerFeaturesWithPatch:
    """Test engineer_features method with patched dependencies"""
    
    def test_engineer_features_segment_not_found(self):
        """Test behavior when segment not found"""
        with patch('app.services.feature_engineering_service.RoadSegment') as MockRoadSegment:
            from app.services.feature_engineering_service import FeatureEngineeringService
            
            mock_db = Mock()
            mock_db.query.return_value.filter.return_value.first.return_value = None
            
            service = FeatureEngineeringService(mock_db)
            result = service.engineer_features("nonexistent")
            
            assert result is None


class TestTemporalFeaturesStandalone:
    """Test temporal feature logic standalone (without DB)"""
    
    def test_rush_hour_logic(self):
        """Test rush hour detection logic"""
        rush_hours = [7, 8, 17, 18]
        non_rush_hours = [0, 6, 9, 12, 16, 19, 23]
        
        for hour in rush_hours:
            is_rush = 1 if hour in [7, 8, 17, 18] else 0
            assert is_rush == 1, f"Hour {hour} should be rush hour"
        
        for hour in non_rush_hours:
            is_rush = 1 if hour in [7, 8, 17, 18] else 0
            assert is_rush == 0, f"Hour {hour} should NOT be rush hour"
    
    def test_weekend_logic(self):
        """Test weekend detection logic"""
        # Monday = 0, Sunday = 6
        for day in range(7):
            is_weekend = 1 if day >= 5 else 0
            if day in [5, 6]:
                assert is_weekend == 1
            else:
                assert is_weekend == 0


class TestFeatureEngineeringEdgeCasesWithPatch:
    """Test edge cases with patched dependencies"""
    
    def test_decimal_speed_conversion(self):
        """Test that Decimal speed values are converted to float"""
        from decimal import Decimal
        
        with patch('app.services.feature_engineering_service.RoadSegment') as MockRoadSegment:
            from app.services.feature_engineering_service import FeatureEngineeringService
            
            mock_db = Mock()
            
            mock_segment = Mock()
            mock_segment.id = "seg_decimal"
            mock_segment.roadName = "Decimal Test Street"
            mock_segment.name = None
            mock_segment.totalLaneNumber = 2
            mock_segment.maximumAllowedSpeed = Decimal("45.5")
            mock_segment.roadClass = "Primary"
            
            mock_db.query.return_value.filter.return_value.first.return_value = mock_segment
            
            service = FeatureEngineeringService(mock_db)
            result = service.get_segment_info("seg_decimal")
            
            assert result is not None
            assert result['max_speed'] == 45.5
            assert isinstance(result['max_speed'], float)
    
    def test_segment_id_fallback_to_id(self):
        """Test segment name fallback to id when both names are None"""
        with patch('app.services.feature_engineering_service.RoadSegment') as MockRoadSegment:
            from app.services.feature_engineering_service import FeatureEngineeringService
            
            mock_db = Mock()
            
            mock_segment = Mock()
            mock_segment.id = "seg_no_name"
            mock_segment.roadName = None
            mock_segment.name = None
            mock_segment.totalLaneNumber = 2
            mock_segment.maximumAllowedSpeed = 40.0
            mock_segment.roadClass = "Secondary"
            
            mock_db.query.return_value.filter.return_value.first.return_value = mock_segment
            
            service = FeatureEngineeringService(mock_db)
            result = service.get_segment_info("seg_no_name")
            
            # Should fall back to segment ID
            assert result['name'] == "seg_no_name"
