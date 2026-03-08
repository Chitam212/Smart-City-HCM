"""
Application Configuration
Load settings from environment variables with fail-fast validation
"""

from pydantic import Field, field_validator, ValidationError
from pydantic_settings import BaseSettings
from typing import List
from functools import lru_cache
import sys


class Settings(BaseSettings):
    # Application Settings
    APP_NAME: str = "Smart Traffic System"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    ENVIRONMENT: str = "development"
    
    # Server Configuration
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    
    # Database Configuration (SQL Server) - REQUIRED
    DB_DRIVER: str = "ODBC Driver 18 for SQL Server"
    DB_SERVER: str = Field(..., description="Database server address (REQUIRED)")
    DB_PORT: int = Field(default=1433, description="Database port")
    DB_NAME: str = Field(..., description="Database name (REQUIRED)")
    DB_AUTH_MODE: str = Field(default="sql", description="Authentication mode: 'windows' or 'sql'")
    DB_USER: str = Field(default="", description="Database username (REQUIRED when DB_AUTH_MODE=sql)")
    DB_PASSWORD: str = Field(default="", description="Database password (REQUIRED when DB_AUTH_MODE=sql)")
    DB_ENCRYPT: str = Field(default="yes", description="Encrypt connection: 'yes' or 'no'")
    DB_TRUST_SERVER_CERTIFICATE: str = Field(default="yes", description="Trust server certificate: 'yes' or 'no'")
    
    # Redis Configuration (Optional)
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: str = ""
    
    # JWT Authentication - REQUIRED
    SECRET_KEY: str = Field(
        ..., 
        min_length=32,
        description="JWT secret key (REQUIRED, min 32 chars)"
    )
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    @field_validator('SECRET_KEY')
    @classmethod
    def validate_secret_key(cls, v: str) -> str:
        """Prevent use of insecure default secret keys"""
        if v in ['your-secret-key-change-this-in-production', 'change-me', 'secret']:
            raise ValueError(
                "SECRET_KEY cannot be a default/placeholder value. "
                "Generate a secure key using: python -c 'import secrets; print(secrets.token_urlsafe(32))'"
            )
        return v
    
    @field_validator('DB_AUTH_MODE')
    @classmethod
    def validate_auth_mode(cls, v: str) -> str:
        """Validate DB authentication mode"""
        if v.lower() not in ['windows', 'sql']:
            raise ValueError("DB_AUTH_MODE must be 'windows' or 'sql'")
        return v.lower()
    
    @field_validator('DB_USER')
    @classmethod
    def validate_db_user(cls, v: str, info) -> str:
        """Validate DB_USER is provided for SQL auth mode"""
        values = info.data
        if values.get('DB_AUTH_MODE', 'sql').lower() == 'sql' and not v:
            raise ValueError("DB_USER is required when DB_AUTH_MODE=sql")
        return v
    
    @field_validator('DB_PASSWORD')
    @classmethod
    def validate_db_password(cls, v: str, info) -> str:
        """Validate DB_PASSWORD is provided for SQL auth mode"""
        values = info.data
        if values.get('DB_AUTH_MODE', 'sql').lower() == 'sql' and not v:
            raise ValueError("DB_PASSWORD is required when DB_AUTH_MODE=sql")
        return v
    
    # External APIs
    GOOGLE_MAPS_API_KEY: str = ""
    HERE_MAPS_API_KEY: str = ""
    OPENWEATHER_API_KEY: str = ""
    
    # ML Model Paths
    SAVED_MODELS_DIR: str = Field(
        default="../ml-pipeline/models/saved_models",
        description="Directory containing trained ML model files (.pkl)"
    )
    LSTM_MODEL_PATH: str = "../ml-pipeline/models/saved_models/lstm_traffic_model.h5"
    XGBOOST_MODEL_PATH: str = "../ml-pipeline/models/saved_models/xgboost_traffic_model.pkl"
    PROPHET_MODEL_PATH: str = "../ml-pipeline/models/saved_models/prophet_traffic_model.pkl"
    
    # CORS Settings
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:8000",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
        "http://127.0.0.1:8000"
    ]
    
    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "../logs/app.log"
    
    # Rate Limiting
    RATE_LIMIT_PER_MINUTE: int = 60
    
    # Cache Settings
    CACHE_TTL: int = 300
    ENABLE_CACHE: bool = True
    
    # STRICT REAL MODE - Fail-fast validation
    STRICT_REAL_MODE: bool = Field(
        default=False,
        description="If True, require REAL database and ML models at startup (no fallbacks allowed)"
    )
    
    # ==========================================================================
    # A*-OSM Routing Engine Configuration
    # ==========================================================================
    ROUTING_ENGINE: str = Field(
        default="A_STAR_OSM",
        description="Routing engine to use: 'A_STAR_OSM' (real road network) or 'LEGACY' (DB segments)"
    )
    OSM_FILE_PATH: str = Field(
        default="../../hcmc_10streets.osm",
        description="Path to OSM file for road network graph (relative to backend dir)"
    )
    OSM_GRAPH_CACHE_PATH: str = Field(
        default="./osm_graph_cache.pkl",
        description="Path to cache built OSM graph for faster startup"
    )
    
    @field_validator('ROUTING_ENGINE')
    @classmethod
    def validate_routing_engine(cls, v: str) -> str:
        """Validate routing engine setting"""
        valid_engines = ['A_STAR_OSM', 'LEGACY']
        if v.upper() not in valid_engines:
            raise ValueError(f"ROUTING_ENGINE must be one of: {valid_engines}")
        return v.upper()
    
    # Routing Cost Function Settings
    LEGACY_COST_MODE: bool = Field(
        default=False,
        description="If True, use legacy heuristic cost function (congestion_factor * incident_penalty multipliers)"
    )
    FALLBACK_SPEED_RATIO: float = Field(
        default=0.7,
        ge=0.1,
        le=1.0,
        description="Ratio of max_speed to use when ML prediction unavailable (0.1-1.0)"
    )
    INCIDENT_ACCIDENT_DELAY_MINUTES: float = Field(
        default=10.0,
        ge=0.0,
        description="Fixed delay in minutes added for accident incidents"
    )
    INCIDENT_CONSTRUCTION_DELAY_MINUTES: float = Field(
        default=5.0,
        ge=0.0,
        description="Fixed delay in minutes added for construction zones"
    )
    
    @property
    def database_url(self) -> str:
        """Construct SQL Server connection string with proper encoding"""
        from urllib.parse import quote_plus
        
        if self.DB_AUTH_MODE.lower() == "windows":
            # Windows Authentication connection string
            params = [
                f"DRIVER={{{self.DB_DRIVER}}}",
                f"SERVER={self.DB_SERVER}",
                f"DATABASE={self.DB_NAME}",
                "Trusted_Connection=yes",
                f"Encrypt={self.DB_ENCRYPT}",
                f"TrustServerCertificate={self.DB_TRUST_SERVER_CERTIFICATE}"
            ]
            connection_string = ";".join(params)
            return f"mssql+pyodbc:///?odbc_connect={quote_plus(connection_string)}"
        else:
            # SQL Server Authentication connection string
            params = [
                f"DRIVER={{{self.DB_DRIVER}}}",
                f"SERVER={self.DB_SERVER}",
                f"DATABASE={self.DB_NAME}",
                f"UID={self.DB_USER}",
                f"PWD={self.DB_PASSWORD}",
                f"Encrypt={self.DB_ENCRYPT}",
                f"TrustServerCertificate={self.DB_TRUST_SERVER_CERTIFICATE}"
            ]
            connection_string = ";".join(params)
            return f"mssql+pyodbc:///?odbc_connect={quote_plus(connection_string)}"
    
    class Config:
        env_file = ".env.local"
        env_file_encoding = "utf-8"
        case_sensitive = True
        # Also try .env if .env.local doesn't exist (for backward compatibility)
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    """
    Get cached settings instance with fail-fast validation.
    
    Raises:
        ValidationError: If required environment variables are missing or invalid
    """
    try:
        return Settings()
    except ValidationError as e:
        # Print clear error message about missing env vars
        print("\n" + "="*80)
        print("❌ CONFIGURATION ERROR: Required environment variables missing or invalid")
        print("="*80)
        print("\nMissing/Invalid Variables:")
        for error in e.errors():
            field = ".".join(str(loc) for loc in error['loc'])
            msg = error['msg']
            print(f"  • {field}: {msg}")
        
        print("\n" + "="*80)
        print("📋 SETUP INSTRUCTIONS:")
        print("="*80)
        print("1. Copy .env.example to .env.local")
        print("   cp backend/.env.example backend/.env.local")
        print("\n2. Edit .env.local and fill in your values:")
        print("   - DB_SERVER, DB_NAME")
        print("   - DB_AUTH_MODE: 'windows' (no user/pass) or 'sql' (requires user/pass)")
        print("   - If DB_AUTH_MODE=sql: DB_USER, DB_PASSWORD")
        print("   - SECRET_KEY (generate with: python -c 'import secrets; print(secrets.token_urlsafe(32))')")
        print("\n3. Restart the application")
        print("="*80 + "\n")
        
        sys.exit(1)


settings = get_settings()
