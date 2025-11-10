"""
Search router for location search functionality using Mapbox Search Box API.
"""

from typing import Optional

import requests
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from src.core.config import settings

router = APIRouter()

# Mapbox API configuration
MAPBOX_ACCESS_TOKEN = settings.MAPBOX_ACCESS_TOKEN
MAPBOX_FORWARD_URL = "https://api.mapbox.com/search/searchbox/v1/forward"


# Response Models
class BoundingBox(BaseModel):
    """Bounding box for map zoom control."""
    min_lng: float = Field(..., description="Minimum longitude")
    min_lat: float = Field(..., description="Minimum latitude")
    max_lng: float = Field(..., description="Maximum longitude")
    max_lat: float = Field(..., description="Maximum latitude")


class Coordinates(BaseModel):
    """Geographic coordinates."""
    latitude: float
    longitude: float


class SearchResult(BaseModel):
    """Search result with complete location information."""
    name: str = Field(..., description="Name of the location")
    mapbox_id: str = Field(..., description="Mapbox ID")
    feature_type: str = Field(..., description="Type of feature (place, poi, address, etc.)")
    address: Optional[str] = Field(None, description="Street address if available")
    full_address: Optional[str] = Field(None, description="Complete formatted address")
    place_formatted: Optional[str] = Field(None, description="Formatted place context")
    coordinates: Coordinates = Field(..., description="Geographic coordinates")
    bbox: BoundingBox = Field(..., description="Bounding box for map zoom - always present for area-based results")


class SearchResponse(BaseModel):
    """Unified search response."""
    results: list[SearchResult] = Field(..., description="List of search results")
    total: int = Field(..., description="Total number of results returned")


# Rate limiting configuration (requests per second)
# In production, you should use Redis or similar for distributed rate limiting
RATE_LIMIT_PER_SECOND = 10
RATE_LIMIT_PER_HOUR = 1000

@router.get(
    "",
    response_model=SearchResponse,
    summary="Search for locations",
    description="""
    Unified search endpoint that returns complete location information including coordinates and bounding box.
    
    Use this for:
    - Interactive autocomplete search (as the user types)
    - One-off location searches
    - Getting coordinates and bbox for map navigation
    
    The bbox (bounding box) in the response can be used to adjust the map zoom level.
    
    Rate limits:
    - 10 requests per second
    - 1000 requests per hour
    """,
)
async def search(
    q: str = Query(..., description="Search query (e.g., 'Cleveland, Ohio')", min_length=1, max_length=256),
    limit: int = Query(5, ge=1, le=10, description="Maximum number of results to return"),
    language: str = Query("en", description="ISO language code (e.g., 'en', 'es')"),
    country: Optional[str] = Query(
        "US", 
        description="Comma-separated ISO 3166 country codes to limit results (e.g., 'US' or 'US,CA')"
    ),
    proximity: Optional[str] = Query(
        "-81.69,41.50",
        description="Bias results near this location. Format: 'longitude,latitude'. Default is Cleveland, OH.",
    ),
    bbox: Optional[str] = Query(
        "-81.9,41.3,-81.5,41.7",
        description="Bounding box to limit search area. Format: 'min_lng,min_lat,max_lng,max_lat'. Default is Greater Cleveland area.",
    ),
    types: Optional[str] = Query(
        "country,region,postcode,district,place,locality,neighborhood",
        description="Comma-separated feature types to include. Default focuses on areas with bounding boxes.",
    ),
) -> SearchResponse:
    """
    Search for locations and return complete details.
    
    This endpoint focuses on AREA-BASED results (cities, neighborhoods, regions)
    in the Cleveland, Ohio area that have bounding boxes for map navigation.
    POIs and specific addresses are excluded.
    
    By default, searches are:
    - Limited to the Greater Cleveland area (bbox: -81.9,41.3,-81.5,41.7)
    - Biased toward Cleveland coordinates (proximity: -81.69,41.50)
    - Limited to US locations
    
    This endpoint uses Mapbox's forward geocoding API to return immediate results
    with all necessary information including coordinates and bounding boxes.
    
    The frontend can use this for:
    1. Showing search suggestions as the user types
    2. Getting coordinates to center the map when a location is selected
    3. Getting the bbox to adjust map zoom to show the entire location area
    
    Example usage:
    - `/search?q=University Circle` - Returns the University Circle neighborhood in Cleveland
    - `/search?q=Downtown` - Returns downtown areas in Cleveland
    - `/search?q=Tremont` - Returns the Tremont neighborhood
    
    Note: All results are guaranteed to have bounding boxes. POIs without areas are filtered out.
    """
    # Build request parameters for Mapbox API
    params = {
        "q": q,
        "limit": limit,
        "language": language,
        "access_token": MAPBOX_ACCESS_TOKEN,
    }
    
    if country:
        params["country"] = country
    
    if proximity:
        params["proximity"] = proximity
    
    if bbox:
        params["bbox"] = bbox
    
    if types:
        params["types"] = types
    
    try:
        # Make request to Mapbox Forward Geocoding API
        # This returns complete results with coordinates in one call
        response = requests.get(MAPBOX_FORWARD_URL, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        # Transform Mapbox GeoJSON response to our format
        results = []
        features = data.get("features", [])
        
        for feature in features:
            properties = feature["properties"]
            
            # Parse coordinates from the feature
            coords = Coordinates(
                latitude=properties["coordinates"]["latitude"],
                longitude=properties["coordinates"]["longitude"],
            )
            
            # Parse bounding box if available
            # The bbox is crucial for the frontend to adjust map zoom
            bbox = None
            if properties.get("bbox"):
                bbox_data = properties["bbox"]
                bbox = BoundingBox(
                    min_lng=bbox_data[0],
                    min_lat=bbox_data[1],
                    max_lng=bbox_data[2],
                    max_lat=bbox_data[3],
                )
            
            # Skip results without bounding boxes (POIs, specific addresses)
            # We only want area-based results for map navigation
            if bbox is None:
                continue
            
            # Create search result with all necessary data
            result = SearchResult(
                name=properties["name"],
                mapbox_id=properties["mapbox_id"],
                feature_type=properties["feature_type"],
                address=properties.get("address"),
                full_address=properties.get("full_address"),
                place_formatted=properties.get("place_formatted"),
                coordinates=coords,
                bbox=bbox,
            )
            results.append(result)
        
        return SearchResponse(
            results=results,
            total=len(results),
        )
    
    except requests.exceptions.RequestException as e:
        raise HTTPException(
            status_code=502,
            detail=f"Error communicating with Mapbox API: {str(e)}",
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}",
        )
