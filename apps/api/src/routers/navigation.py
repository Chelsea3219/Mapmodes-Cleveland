"""
Walk navigation/directions router for the MapsModes API.

Provides turn-by-turn walking directions between two points using OSMnx.
"""

from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from src.services.navigation_service import NavigationService

router = APIRouter()

# Initialize navigation service
navigation_service = NavigationService()


class Coordinates(BaseModel):
    """Geographic coordinates."""
    latitude: float = Field(..., description="Latitude coordinate")
    longitude: float = Field(..., description="Longitude coordinate")


class RouteStep(BaseModel):
    """A single step in the navigation route."""
    instruction: str = Field(..., description="Turn-by-turn instruction")
    distance_meters: float = Field(..., description="Distance for this step in meters")
    duration_seconds: float = Field(..., description="Estimated time for this step in seconds")
    start_location: Coordinates = Field(..., description="Starting coordinates for this step")
    end_location: Coordinates = Field(..., description="Ending coordinates for this step")
    street_name: str | None = Field(None, description="Name of the street for this step")
    maneuver: str | None = Field(None, description="Type of maneuver (turn, continue, etc.)")


class RouteSummary(BaseModel):
    """Summary information for the entire route."""
    total_distance_meters: float = Field(..., description="Total distance of the route")
    total_duration_seconds: float = Field(..., description="Total estimated walking time")
    num_steps: int = Field(..., description="Number of steps in the route")
    start_address: str | None = Field(None, description="Starting address (if available)")
    end_address: str | None = Field(None, description="Destination address (if available)")


class NavigationRoute(BaseModel):
    """Complete navigation route with turn-by-turn directions."""
    origin: Coordinates = Field(..., description="Route starting point")
    destination: Coordinates = Field(..., description="Route ending point")
    summary: RouteSummary = Field(..., description="Route summary information")
    steps: list[RouteStep] = Field(..., description="Turn-by-turn directions")
    geometry: dict[str, Any] = Field(..., description="GeoJSON LineString of the complete route")
    walk_score_avg: float | None = Field(None, description="Average walk score along the route")


class NavigationError(BaseModel):
    """Error response for navigation requests."""
    error: str = Field(..., description="Error type")
    message: str = Field(..., description="Detailed error message")
    suggestions: list[str] | None = Field(None, description="Suggested fixes")


@router.get(
    "/directions",
    response_model=NavigationRoute,
    summary="Get walking directions between two points",
    description="""
    Calculate turn-by-turn walking directions between two locations.
    
    This endpoint uses the pre-computed OSMnx walking network for Cleveland, Ohio
    to generate optimal walking routes with:
    - Turn-by-turn instructions
    - Distance and time estimates
    - Street names and maneuvers
    - Full route geometry for map display
    - Average walk score along the route
    
    The route minimizes travel time while following actual pedestrian pathways.
    
    Rate limits:
    - 10 requests per second
    - 1000 requests per hour
    """,
)
async def get_walking_directions(
    origin_lat: float = Query(..., description="Starting point latitude", ge=-90, le=90),
    origin_lng: float = Query(..., description="Starting point longitude", ge=-180, le=180),
    dest_lat: float = Query(..., description="Destination latitude", ge=-90, le=90),
    dest_lng: float = Query(..., description="Destination longitude", ge=-180, le=180),
    alternatives: bool = Query(False, description="Return alternative routes if available"),
    include_walk_score: bool = Query(True, description="Include walk score analysis along route"),
) -> NavigationRoute:
    """
    Get turn-by-turn walking directions between two points.
    
    Example usage:
    - `/navigation/directions?origin_lat=41.5&origin_lng=-81.7&dest_lat=41.51&dest_lng=-81.69`
    
    The response includes:
    1. Complete route geometry (GeoJSON) for map visualization
    2. Turn-by-turn steps with instructions and distances
    3. Time estimates based on average walking speed
    4. Street names for each segment
    5. Optional walk score analysis
    
    Note: Both origin and destination must be within Cleveland, Ohio area.
    """
    try:
        # Calculate the route using the navigation service
        route_data = navigation_service.calculate_route(
            origin_lat=origin_lat,
            origin_lng=origin_lng,
            dest_lat=dest_lat,
            dest_lng=dest_lng,
            include_walk_score=include_walk_score,
        )
        
        if not route_data:
            raise HTTPException(
                status_code=404,
                detail="No route found between the specified points. "
                       "Please ensure both locations are within Cleveland, Ohio and are accessible by foot."
            )
        
        # Parse the route data into response model
        origin = Coordinates(latitude=origin_lat, longitude=origin_lng)
        destination = Coordinates(latitude=dest_lat, longitude=dest_lng)
        
        steps = [
            RouteStep(
                instruction=step["instruction"],
                distance_meters=step["distance_meters"],
                duration_seconds=step["duration_seconds"],
                start_location=Coordinates(
                    latitude=step["start_location"]["lat"],
                    longitude=step["start_location"]["lng"]
                ),
                end_location=Coordinates(
                    latitude=step["end_location"]["lat"],
                    longitude=step["end_location"]["lng"]
                ),
                street_name=step.get("street_name"),
                maneuver=step.get("maneuver"),
            )
            for step in route_data["steps"]
        ]
        
        summary = RouteSummary(
            total_distance_meters=route_data["summary"]["total_distance_meters"],
            total_duration_seconds=route_data["summary"]["total_duration_seconds"],
            num_steps=len(steps),
            start_address=route_data["summary"].get("start_address"),
            end_address=route_data["summary"].get("end_address"),
        )
        
        return NavigationRoute(
            origin=origin,
            destination=destination,
            summary=summary,
            steps=steps,
            geometry=route_data["geometry"],
            walk_score_avg=route_data.get("walk_score_avg"),
        )
        
    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error calculating route: {str(e)}"
        )


@router.get(
    "/route-summary",
    response_model=RouteSummary,
    summary="Get route summary without turn-by-turn directions",
    description="""
    Get a quick summary of the walking route without detailed turn-by-turn directions.
    
    Useful for quick distance/time estimates or when full directions aren't needed.
    Faster than the full /directions endpoint.
    """,
)
async def get_route_summary(
    origin_lat: float = Query(..., description="Starting point latitude", ge=-90, le=90),
    origin_lng: float = Query(..., description="Starting point longitude", ge=-180, le=180),
    dest_lat: float = Query(..., description="Destination latitude", ge=-90, le=90),
    dest_lng: float = Query(..., description="Destination longitude", ge=-180, le=180),
) -> RouteSummary:
    """
    Get a summary of the route between two points without detailed steps.
    
    Returns only:
    - Total distance
    - Estimated walking time
    - Number of turns/steps
    
    This is faster than the full directions endpoint when you only need basic info.
    """
    try:
        # Calculate just the summary
        summary_data = navigation_service.calculate_route_summary(
            origin_lat=origin_lat,
            origin_lng=origin_lng,
            dest_lat=dest_lat,
            dest_lng=dest_lng,
        )
        
        if not summary_data:
            raise HTTPException(
                status_code=404,
                detail="No route found between the specified points."
            )
        
        return RouteSummary(
            total_distance_meters=summary_data["total_distance_meters"],
            total_duration_seconds=summary_data["total_duration_seconds"],
            num_steps=summary_data.get("num_steps", 0),
            start_address=summary_data.get("start_address"),
            end_address=summary_data.get("end_address"),
        )
        
    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error calculating route summary: {str(e)}"
        )
