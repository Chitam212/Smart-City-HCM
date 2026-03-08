"""
Test configuration and fixtures for Smart Transport Backend
"""

import sys
import os
from pathlib import Path
from unittest.mock import Mock, MagicMock

# Set dummy environment variables before any imports
# This allows tests to run without .env.local file
os.environ.setdefault("DB_SERVER", "test-server")
os.environ.setdefault("DB_NAME", "test-db")
os.environ.setdefault("DB_USER", "test-user")
os.environ.setdefault("DB_PASSWORD", "test-password")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-testing-only-min-32-chars-long")
os.environ.setdefault("ENVIRONMENT", "test")

# Add backend to Python path for imports
BACKEND_PATH = Path(__file__).parent.parent
if str(BACKEND_PATH) not in sys.path:
    sys.path.insert(0, str(BACKEND_PATH))

# Mock database connection to prevent actual DB connections during import
# This must be done BEFORE importing any app modules
sys.modules['pyodbc'] = Mock()
sys.modules['pymssql'] = Mock()

# Mock pandas and numpy if not available (Python 3.14 compatibility)
try:
    import pandas
except ImportError:
    mock_pandas = MagicMock()
    mock_pandas.DataFrame = MagicMock
    mock_pandas.Series = MagicMock
    sys.modules['pandas'] = mock_pandas

try:
    import numpy
except ImportError:
    mock_numpy = MagicMock()
    mock_numpy.array = MagicMock(return_value=[])
    mock_numpy.float64 = float
    mock_numpy.int64 = int
    sys.modules['numpy'] = mock_numpy

# Mock SQLAlchemy engine to prevent DB connection attempts
mock_engine = MagicMock()
mock_session = MagicMock()
mock_base = MagicMock()

# Mock the database module
class MockDatabase:
    engine = mock_engine
    SessionLocal = MagicMock(return_value=mock_session)
    Base = mock_base
    
    def get_db():
        """Mock database session generator"""
        try:
            yield mock_session
        finally:
            pass

sys.modules['app.core.database'] = MockDatabase()
