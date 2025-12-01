"""
Application configuration settings.
"""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # AWS Configuration
    AWS_REGION: str = "us-east-2"
    AWS_PROFILE: str = "default"

    # Athena Configuration
    ATHENA_WORKGROUP: str = "mapsmodes-workgroup"
    ATHENA_DATABASE: str = "mapsmodes_curated"
    ATHENA_OUTPUT_LOCATION: str = "s3://mapsmodes-athena-results/"

    # S3 Bucket Configuration
    S3_RAW_BUCKET: str = "mapsmodes-raw-data"
    S3_CURATED_BUCKET: str = "mapsmodes-curated-data"
    S3_TOPO_BUCKET: str = "mapsmodes-topology-tiles"

    # API Configuration
    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://localhost:3000",
        "http://mapsmodes-dev-frontend.s3-website.us-east-2.amazonaws.com",
        "https://p98g6mous6.execute-api.us-east-2.amazonaws.com",
    ]
    API_LOG_LEVEL: str = "INFO"

    # Mapbox Configuration
    MAPBOX_ACCESS_TOKEN: str = "pk.eyJ1Ijoib25zOCIsImEiOiJjbWZtdHdjc2cwNW54Mm5vYnNnZG8wZ21oIn0.9tlrmPqU8eHZGF2boBgAWQ"

    class Config:
        env_file = ".env"


# Global settings instance
settings = Settings()
