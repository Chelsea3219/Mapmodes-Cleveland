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


class ContextInfo(BaseModel):
    """Context information about the location."""
    street: Optional[str] = Field(None, description="Street name")
    neighborhood: Optional[str] = Field(None, description="Neighborhood name")
    postcode: Optional[str] = Field(None, description="Postal/ZIP code")
    place: Optional[str] = Field(None, description="City/place name")
    region: Optional[str] = Field(None, description="State/region name")
    country: Optional[str] = Field(None, description="Country name")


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
    bbox: Optional[BoundingBox] = Field(None, description="Bounding box for map zoom (areas only)")
    context: Optional[ContextInfo] = Field(None, description="Context information (street, city, etc.)")
    poi_category: Optional[str] = Field(None, description="POI category if this is a point of interest")
    poi_category_ids: Optional[list[str]] = Field(None, description="POI category IDs")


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
        None,
        description="Comma-separated feature types to include (e.g., 'poi,address,place'). If not specified, includes all types.",
    ),
    include_pois: bool = Query(
        True,
        description="Include points of interest (POIs) in results",
    ),
    include_addresses: bool = Query(
        True,
        description="Include specific street addresses in results",
    ),
) -> SearchResponse:
    """
    Search for locations and return complete details.
    
    This endpoint supports searching for:
    - **Neighborhoods & Places**: University Circle, Tremont, Downtown Cleveland
    - **POIs (Points of Interest)**: Museums, restaurants, parks, businesses
    - **Addresses**: Specific street addresses like "1234 Euclid Ave"
    - **Regions**: Cities, districts, postal codes
    
    By default, searches include all types (places, POIs, addresses) and are:
    - Limited to the Greater Cleveland area (bbox: -81.9,41.3,-81.5,41.7)
    - Biased toward Cleveland coordinates (proximity: -81.69,41.50)
    - Limited to US locations
    
    Use `include_pois=false` or `include_addresses=false` to filter result types.
    
    Example queries:
    - "Cleveland Museum of Art" - Returns the specific POI
    - "1234 Euclid Ave" - Returns the specific address
    - "University Circle" - Returns the neighborhood area
    - "coffee shop" - Returns nearby coffee shops (POIs)
    - "Tremont" - Returns the Tremont neighborhood
    """
    # Build types list based on filters
    if types is None:
        type_list = []
        # Always include area-based types
        type_list.extend(["country", "region", "postcode", "district", "place", "locality", "neighborhood", "street"])
        # Add POIs and addresses based on flags
        if include_pois:
            type_list.append("poi")
        if include_addresses:
            type_list.append("address")
        types = ",".join(type_list)
    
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
            bbox = None
            if properties.get("bbox"):
                bbox_data = properties["bbox"]
                bbox = BoundingBox(
                    min_lng=bbox_data[0],
                    min_lat=bbox_data[1],
                    max_lng=bbox_data[2],
                    max_lat=bbox_data[3],
                )
            
            # Parse context information
            context = None
            if properties.get("context"):
                ctx = properties["context"]
                context = ContextInfo(
                    street=ctx.get("street", {}).get("name") if ctx.get("street") else None,
                    neighborhood=ctx.get("neighborhood", {}).get("name") if ctx.get("neighborhood") else None,
                    postcode=ctx.get("postcode", {}).get("name") if ctx.get("postcode") else None,
                    place=ctx.get("place", {}).get("name") if ctx.get("place") else None,
                    region=ctx.get("region", {}).get("name") if ctx.get("region") else None,
                    country=ctx.get("country", {}).get("name") if ctx.get("country") else None,
                )
            
            # Get POI information if available
            poi_category = None
            poi_category_ids = None
            if properties.get("poi_category"):
                # Handle both string and list formats from Mapbox
                cat = properties["poi_category"]
                poi_category = cat[0] if isinstance(cat, list) else cat
            if properties.get("poi_category_ids"):
                poi_category_ids = properties["poi_category_ids"]
            
            # Create search result with all necessary data
            # Now includes POIs and addresses, not just areas
            result = SearchResult(
                name=properties["name"],
                mapbox_id=properties["mapbox_id"],
                feature_type=properties["feature_type"],
                address=properties.get("address"),
                full_address=properties.get("full_address"),
                place_formatted=properties.get("place_formatted"),
                coordinates=coords,
                bbox=bbox,  # May be None for POIs/addresses
                context=context,
                poi_category=poi_category,
                poi_category_ids=poi_category_ids,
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
