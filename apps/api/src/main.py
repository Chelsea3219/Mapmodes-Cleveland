"""
MapsModes FastAPI Application

Main application entry point for the MapsModes API.
Deployed on AWS Lambda via Mangum ASGI adapter.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from mangum import Mangum

from src.routers import health, tracts, scatter, scenario
from src.core.config import settings

# Create FastAPI application
app = FastAPI(
    title="MapsModes API",
    description="API for neighborhood walkability and bikeability data",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(health.router, prefix="/health", tags=["health"])
app.include_router(tracts.router, prefix="/tracts", tags=["tracts"])
app.include_router(scatter.router, prefix="/scatter", tags=["scatter"])
app.include_router(scenario.router, prefix="/scenario", tags=["scenario"])

# Create Lambda handler
lambda_handler = Mangum(app, lifespan="off")

if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
