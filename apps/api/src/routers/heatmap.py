"""
Heatmap data endpoints for walk score visualization.
"""

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from src.services.bike_score_service import BikeScoreService
from src.services.walk_score_service import WalkScoreService

logger = logging.getLogger(__name__)

router = APIRouter()

# Initialize enhanced walk score service and bike score service
walk_score_service = WalkScoreService()
bike_score_service = BikeScoreService()

# AWS Lambda response size limit is 6MB
MAX_RESPONSE_SIZE_MB = 5.5  # Leave some buffer
MAX_FEATURES_FULL_GEOMETRY = 10000  # Reasonable limit for full geometries


@router.get("/walk-scores")
async def get_walk_score_heatmap(
    min_lng: float = Query(..., description="Minimum longitude (bbox)"),
    min_lat: float = Query(..., description="Minimum latitude (bbox)"),
    max_lng: float = Query(..., description="Maximum longitude (bbox)"),
    max_lat: float = Query(..., description="Maximum latitude (bbox)"),
    format: str = Query("geojson", description="Response format (geojson/points)"),
    geometry_type: str = Query(
        "simple",
        regex="^(simple|full)$",
        description="Geometry type: 'simple' (2-point lines, fast) or 'full' (OSM curves, accurate)",
    ),
    max_features: int = Query(
        MAX_FEATURES_FULL_GEOMETRY,
        description="Maximum features to return (prevents payload overflow)",
    ),
) -> dict[str, Any]:
    """
    Get walk score heatmap data for a bounding box.

    Returns either:
    - GeoJSON LineString features (street segments with walk scores)
    - Point features (individual walk score locations)

    Geometry types:
    - 'simple': Fast 2-point LineStrings (good for zoom < 14)
    - 'full': Full OSM geometries via Overpass API (perfect alignment, slower)

    Note: AWS Lambda has a 6MB response limit. If you get 413 errors,
    reduce the bounding box size or use max_features parameter.
    """
    if format == "geojson":
        # Return street segments as LineString features
        use_full_geometry = geometry_type == "full"

        features = walk_score_service.get_street_segments_in_bbox(
            min_lng=min_lng,
            min_lat=min_lat,
            max_lng=max_lng,
            max_lat=max_lat,
            use_full_geometry=use_full_geometry,
        )

        # Apply feature limit to prevent payload overflow
        if len(features) > max_features:
            logger.warning(
                f"Limiting response from {len(features)} to {max_features} features"
            )
            features = features[:max_features]

        score_range = {"min": 0, "max": 0}
        if features:
            scores = [f["properties"]["walk_score"] for f in features]
            score_range = {"min": min(scores), "max": max(scores)}

        return {
            "type": "FeatureCollection",
            "bbox": [min_lng, min_lat, max_lng, max_lat],
            "metadata": {
                "data_type": "street_segments",
                "features_count": len(features),
                "city": "Cleveland",
                "score_range": score_range,
                "geometry_type": geometry_type,
            },
            "features": features,
        }
    else:
        # Return individual points
        points = walk_score_service.get_scores_in_bbox(
            min_lng=min_lng, min_lat=min_lat, max_lng=max_lng, max_lat=max_lat
        )

        features = [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [p["lon"], p["lat"]]},
                "properties": {
                    "id": p["id"],
                    "walk_score": p["score"],
                    "intensity": min(p["score"] / 500, 1.0),  # Normalize for viz
                },
            }
            for p in points
        ]

        return {
            "type": "FeatureCollection",
            "bbox": [min_lng, min_lat, max_lng, max_lat],
            "metadata": {
                "data_type": "points",
                "features_count": len(features),
                "city": "Cleveland",
            },
            "features": features,
        }


@router.get("/bike-scores")
async def get_bike_score_heatmap(
    min_lng: float = Query(..., description="Minimum longitude (bbox)"),
    min_lat: float = Query(..., description="Minimum latitude (bbox)"),
    max_lng: float = Query(..., description="Maximum longitude (bbox)"),
    max_lat: float = Query(..., description="Maximum latitude (bbox)"),
    format: str = Query("geojson", description="Response format (geojson/points)"),
    geometry_type: str = Query(
        "simple",
        regex="^(simple|full)$",
        description="Geometry type: 'simple' (2-point lines, fast) or 'full' (OSM curves, accurate)",
    ),
    max_features: int = Query(
        MAX_FEATURES_FULL_GEOMETRY,
        description="Maximum features to return (prevents payload overflow)",
    ),
) -> dict[str, Any]:
    """
    Get bike score heatmap data for a bounding box.

    Returns either:
    - GeoJSON LineString features (bike network segments with bike scores)
    - Point features (individual bike score locations)

    Geometry types:
    - 'simple': Fast 2-point LineStrings (good for zoom < 14)
    - 'full': Full OSM geometries for bike paths (perfect alignment)

    Bike scores are calculated based on:
    - Bike infrastructure (protected lanes, bike paths, shared lanes)
    - Network connectivity (intersection density)
    - Street characteristics (slope, traffic volume)

    Note: AWS Lambda has a 6MB response limit. If you get 413 errors,
    reduce the bounding box size or use max_features parameter.
    """
    if format == "geojson":
        # Return bike network segments as LineString features
        use_full_geometry = geometry_type == "full"

        features = bike_score_service.get_bike_segments_in_bbox(
            min_lng=min_lng,
            min_lat=min_lat,
            max_lng=max_lng,
            max_lat=max_lat,
            use_full_geometry=use_full_geometry,
            max_features=max_features,
        )

        score_range = {"min": 0, "max": 0}
        if features:
            scores = [f["properties"]["bike_score"] for f in features]
            score_range = {"min": min(scores), "max": max(scores)}

        return {
            "type": "FeatureCollection",
            "bbox": [min_lng, min_lat, max_lng, max_lat],
            "metadata": {
                "data_type": "bike_segments",
                "features_count": len(features),
                "city": "Cleveland",
                "score_range": score_range,
                "geometry_type": geometry_type,
                "score_factors": [
                    "bike_infrastructure",
                    "network_connectivity",
                ],
            },
            "features": features,
        }
    else:
        # Return individual bike score points
        points = bike_score_service.get_scores_in_bbox(
            min_lng=min_lng, min_lat=min_lat, max_lng=max_lng, max_lat=max_lat
        )

        features = [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [p["lon"], p["lat"]]},
                "properties": {
                    "id": p["id"],
                    "bike_score": p["score"],
                    "intensity": min(p["score"] / 500, 1.0),  # Normalize for viz
                },
            }
            for p in points
        ]

        return {
            "type": "FeatureCollection",
            "bbox": [min_lng, min_lat, max_lng, max_lat],
            "metadata": {
                "data_type": "bike_points",
                "features_count": len(features),
                "city": "Cleveland",
            },
            "features": features,
        }
