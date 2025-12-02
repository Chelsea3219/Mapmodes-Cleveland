"""
MapsModes FastAPI Application

Main application entry point for the MapsModes API.
Deployed on AWS Lambda via Mangum ASGI adapter.
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from mangum import Mangum

from src.middleware.rate_limit import RateLimitMiddleware
from src.routers import health, heatmap, navigation, scatter, scenario, scores, search, tracts, transit

# Create FastAPI application
app = FastAPI(
    title="MapsModes API",
    description="API for neighborhood walkability and bikeability data",
    version="0.1.0",
    docs_url=None,  # Disable default docs, we'll create custom ones
    redoc_url="/redoc",
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for now to test
    allow_credentials=False,  # Must be False when allow_origins is ["*"]
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add rate limiting middleware (10 req/sec, 1000 req/hour for search endpoints)
app.add_middleware(RateLimitMiddleware, requests_per_second=10, requests_per_hour=1000)

# Include routers
app.include_router(health.router, prefix="/health", tags=["health"])
app.include_router(scores.router, prefix="/scores", tags=["scores"])
app.include_router(heatmap.router, prefix="/heatmap", tags=["heatmap"])
app.include_router(tracts.router, prefix="/tracts", tags=["tracts"])
app.include_router(scatter.router, prefix="/scatter", tags=["scatter"])
app.include_router(scenario.router, prefix="/scenario", tags=["scenario"])
app.include_router(search.router, prefix="/search", tags=["search"])
app.include_router(navigation.router, prefix="/navigation", tags=["navigation"])
app.include_router(transit.router, tags=["transit"])


# Custom OpenAPI endpoint to ensure CORS headers are included
@app.get("/openapi.json", include_in_schema=False)
async def get_openapi() -> JSONResponse:
    """Custom OpenAPI endpoint with CORS headers."""
    return JSONResponse(content=app.openapi())


# Custom Swagger UI docs endpoint with correct OpenAPI URL
@app.get("/docs", include_in_schema=False)
async def get_docs(request: Request) -> HTMLResponse:
    """Custom Swagger UI docs with correct OpenAPI URL."""
    # For API Gateway, construct the full URL including the /dev stage
    host = request.headers.get("host", "localhost:8000")
    # Check if we're running on API Gateway (has execute-api in hostname)
    if "execute-api" in host:
        openapi_url = f"https://{host}/dev/openapi.json"
    else:
        # Local development
        openapi_url = f"http://{host}/openapi.json"

    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <link type="text/css" rel="stylesheet" href="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.9.0/swagger-ui.css">
    <link rel="shortcut icon" href="https://fastapi.tiangolo.com/img/favicon.png">
    <title>MapsModes API - Swagger UI</title>
    </head>
    <body>
    <div id="swagger-ui">
    </div>
    <script src="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.9.0/swagger-ui-bundle.js"></script>
    <script>
    const ui = SwaggerUIBundle({{
        url: '{openapi_url}',
        dom_id: '#swagger-ui',
        layout: 'BaseLayout',
        deepLinking: true,
        showExtensions: true,
        showCommonExtensions: true,
        oauth2RedirectUrl: window.location.origin + '/docs/oauth2-redirect',
        presets: [
            SwaggerUIBundle.presets.apis,
            SwaggerUIBundle.SwaggerUIStandalonePreset
        ],
    }})
    </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content)


# Create Lambda handler
lambda_handler = Mangum(app, lifespan="off")

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
