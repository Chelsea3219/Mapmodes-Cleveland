"""
Transit Router

API endpoints for real-time transit data:
- GET /transit/vehicles - Live vehicle positions
- GET /transit/alerts - Service alerts
- GET /transit/arrivals - Arrival predictions for a stop
- GET /transit/score - Transit score for a location
"""

from fastapi import APIRouter, Query, HTTPException
from typing import Optional
from ..services.transit_service import get_transit_service

router = APIRouter(prefix="/transit", tags=["transit"])


@router.get("/vehicles")
async def get_vehicle_positions(
    min_lat: Optional[float] = Query(None, description="Minimum latitude"),
    max_lat: Optional[float] = Query(None, description="Maximum latitude"),
    min_lng: Optional[float] = Query(None, description="Minimum longitude"),
    max_lng: Optional[float] = Query(None, description="Maximum longitude"),
    route_id: Optional[str] = Query(None, description="Filter by route ID"),
):
    """
    Get real-time vehicle positions.
    
    Returns a GeoJSON FeatureCollection of current bus/train positions.
    Data is refreshed every 30-60 seconds from GCRTA GTFS-Realtime feeds.
    
    Example:
        GET /transit/vehicles?min_lat=41.45&max_lat=41.55&min_lng=-81.7&max_lng=-81.5
    """
    service = get_transit_service()
    return service.get_vehicle_positions(
        min_lat=min_lat,
        max_lat=max_lat,
        min_lng=min_lng,
        max_lng=max_lng,
        route_id=route_id,
    )


@router.get("/alerts")
async def get_service_alerts(
    route_id: Optional[str] = Query(None, description="Filter by route ID"),
    active_only: bool = Query(True, description="Only return active alerts"),
):
    """
    Get current service alerts.
    
    Returns alerts about delays, detours, and service disruptions.
    
    Example:
        GET /transit/alerts?route_id=6
    """
    service = get_transit_service()
    return service.get_service_alerts(
        route_id=route_id,
        active_only=active_only,
    )


@router.get("/arrivals")
async def get_arrivals(
    stop_id: str = Query(..., description="Stop ID to get arrivals for"),
    route_id: Optional[str] = Query(None, description="Filter by route ID"),
):
    """
    Get predicted arrivals for a specific stop.
    
    Returns arrival times and delay information.
    
    Example:
        GET /transit/arrivals?stop_id=1234
    """
    service = get_transit_service()
    updates = service.get_trip_updates(
        route_id=route_id,
        stop_id=stop_id,
    )
    return updates


@router.get("/score")
async def get_transit_score(
    lat: float = Query(..., description="Latitude"),
    lng: float = Query(..., description="Longitude"),
    radius: float = Query(500, description="Search radius in meters"),
):
    """
    Calculate transit accessibility score for a location.
    
    Score is 0-100 based on:
    - Proximity to transit stops
    - Service frequency
    - Route coverage
    - Real-time reliability
    
    Example:
        GET /transit/score?lat=41.5032&lng=-81.6087
    """
    service = get_transit_service()
    return service.calculate_transit_score(
        lat=lat,
        lng=lng,
        radius_meters=radius,
    )


@router.get("/routes")
async def get_routes(
    route_type: Optional[int] = Query(None, description="Filter by route type (0=tram, 1=subway, 2=rail, 3=bus)"),
):
    """
    Get list of available transit routes.
    
    Returns route information from static GTFS data.
    """
    service = get_transit_service()
    return service.get_routes(route_type=route_type)


@router.get("/stops")
async def get_nearby_stops(
    lat: Optional[float] = Query(None, description="Latitude for nearby search"),
    lng: Optional[float] = Query(None, description="Longitude for nearby search"),
    radius: float = Query(500, description="Search radius in meters"),
    limit: int = Query(20, description="Maximum stops to return"),
    min_lat: Optional[float] = Query(None, description="Minimum latitude for bbox"),
    max_lat: Optional[float] = Query(None, description="Maximum latitude for bbox"),
    min_lng: Optional[float] = Query(None, description="Minimum longitude for bbox"),
    max_lng: Optional[float] = Query(None, description="Maximum longitude for bbox"),
):
    """
    Get transit stops near a location or within a bounding box.
    
    Use lat/lng/radius for nearby search, or min_lat/max_lat/min_lng/max_lng for bbox.
    
    Example:
        GET /transit/stops?lat=41.5032&lng=-81.6087&radius=300
        GET /transit/stops?min_lat=41.45&max_lat=41.55&min_lng=-81.7&max_lng=-81.5
    """
    service = get_transit_service()
    
    if lat is not None and lng is not None:
        return service.get_nearby_stops(lat=lat, lng=lng, radius_meters=radius, limit=limit)
    else:
        return service.get_stops(
            min_lat=min_lat,
            max_lat=max_lat,
            min_lng=min_lng,
            max_lng=max_lng,
            limit=limit,
        )


@router.get("/frequencies")
async def get_route_frequencies():
    """
    Get service frequency data for routes.
    
    Returns average headways and service spans for each route.
    """
    service = get_transit_service()
    return service.get_route_frequencies()
