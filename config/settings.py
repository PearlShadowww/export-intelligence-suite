import os
from typing import Optional

class Settings:
    """Application settings configuration"""
    
    def __init__(self):
        # Application settings
        self.app_name = "Export Software Suite"
        self.app_version = "1.0.0"
        self.debug = os.getenv("DEBUG", "false").lower() == "true"
        
        # Database settings
        self.database_url = os.getenv(
            "DATABASE_URL", 
            "postgresql://postgres:password@localhost:5432/export_software_suite"
        )
        
        # Security settings
        self.secret_key = os.getenv("SECRET_KEY", "your-secret-key-change-in-production")
        self.algorithm = "HS256"
        self.access_token_expire_minutes = 30
        
        # API settings
        self.api_v1_prefix = "/api/v1"
        self.cors_origins = ["http://localhost:3000", "http://127.0.0.1:3000"]
        
        # File storage settings
        self.upload_dir = os.getenv("UPLOAD_DIR", "./uploads")
        self.max_file_size = 10 * 1024 * 1024  # 10MB
        self.allowed_file_types = [
            "pdf", "doc", "docx", "xls", "xlsx", 
            "jpg", "jpeg", "png", "gif", "txt"
        ]
        
        # Logging settings
        self.log_level = os.getenv("LOG_LEVEL", "INFO")
        self.log_file = os.getenv("LOG_FILE")
        
        # Redis settings (for caching)
        self.redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")

# Create settings instance
settings = Settings()