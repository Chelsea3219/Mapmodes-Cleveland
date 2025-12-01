"""
Location-based scoring endpoints.
"""

from typing import Any

from fastapi import APIRouter, Query
from pydantic import BaseModel

from src.services.bike_score_service import BikeScoreService
from src.services.walk_score_service import WalkScoreService

router = APIRouter()

# Initialize walk score service and bike score service
walk_score_service = WalkScoreService()
bike_score_service = BikeScoreService()


class LocationScores(BaseModel):
    """Location-based scores response model."""

    location: dict[str, Any]
    scores: dict[str, float]
    metadata: dict[str, Any]
    contributing_factors: dict[str, Any]


class LocationRequest(BaseModel):
    """Location scoring request parameters."""

    lat: float
    lng: float
    focus: int = Query(ge=1, le=5, description="Focus region size (1=tight, 5=wide)")
    metrics: str | None = Query(
        None, description="Comma-separated metrics: walk,bike,transit"
    )


@router.get("/location", response_model=LocationScores)
async def get_location_scores(
    lat: float = Query(..., description="Latitude coordinate"),
    lng: float = Query(..., description="Longitude coordinate"),
    focus: int = Query(3, ge=1, le=5, description="Focus region size (1-5)"),
    metrics: str
    | None = Query(None, description="Comma-separated metrics: walk,bike,transit"),
) -> LocationScores:
    """
    Get walk/bike/transit scores for a specific location.

    Returns scores and contributing factors for the specified coordinate
    within the given focus region.
    """
    # Calculate radius based on focus level
    radius_mapping = {1: 250, 2: 500, 3: 1000, 4: 1500, 5: 2000}
    radius = radius_mapping.get(focus, 1000)

    # Parse requested metrics
    requested_metrics = metrics.split(",") if metrics else ["walk", "bike", "transit"]

    # Get walk score from the data science team's calculations
    walk_score_result = walk_score_service.get_score_by_coordinates(
        lat=lat, lng=lng, radius_meters=radius
    )

    # Get bike score
    bike_score_result = bike_score_service.get_score_by_coordinates(
        lat=lat, lng=lng, radius_meters=radius
    )

    # Extract walk score
    walk_score = walk_score_result.get("score", 0)
    walk_nearest_point = walk_score_result.get("nearest_point")
    walk_distance_to_nearest = walk_score_result.get("distance_meters", 0)

    # Extract bike score
    bike_score = bike_score_result.get("score", 0)
    bike_nearest_point = bike_score_result.get("nearest_point")
    bike_distance_to_nearest = bike_score_result.get("distance_meters", 0)

    # Calculate confidence based on distance to nearest point
    # Closer = higher confidence
    if walk_distance_to_nearest is not None:
        walk_confidence = max(0.0, 1.0 - (walk_distance_to_nearest / radius))
    else:
        walk_confidence = 0.0

    if bike_distance_to_nearest is not None:
        bike_confidence = max(0.0, 1.0 - (bike_distance_to_nearest / radius))
    else:
        bike_confidence = 0.0

    return LocationScores(
        location={
            "lat": lat,
            "lng": lng,
            "focus_level": focus,
            "radius_meters": radius,
            "walk_nearest_data_point": walk_nearest_point,
            "walk_distance_to_data_point_meters": walk_distance_to_nearest,
            "bike_nearest_data_point": bike_nearest_point,
            "bike_distance_to_data_point_meters": bike_distance_to_nearest,
        },
        scores={
            "walk_score": walk_score if walk_score else 0.0,
            "bike_score": bike_score if bike_score else 0.0,
            "transit_score": 0.0,  # TODO: Implement transit score
        },
        metadata={
            "city": "Cleveland",
            "data_vintage": "2024",
            "walk_confidence": round(walk_confidence, 2),
            "bike_confidence": round(bike_confidence, 2),
            "data_source": "OSMnx walk/bike score calculations",
            "walk_message": walk_score_result.get("message"),
            "bike_message": bike_score_result.get("message"),
        },
        contributing_factors={
            "walk_score_factors": {
                "amenity_proximity": 1.0 if walk_score and walk_score > 200 else 0.5,
                "data_coverage": walk_confidence,
            },
            "bike_score_factors": {
                "bike_infrastructure": 1.0 if bike_score and bike_score > 200 else 0.5,
                "network_connectivity": 1.0 if bike_score and bike_score > 150 else 0.5,
                "data_coverage": bike_confidence,
            },
        },
    )
