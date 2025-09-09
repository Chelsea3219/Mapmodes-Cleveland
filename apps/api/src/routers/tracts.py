"""
Tract data endpoints.
"""

from typing import Optional
from fastapi import APIRouter, Query
from pydantic import BaseModel

router = APIRouter()


class TractSummaryParams(BaseModel):
    """Parameters for tract summary endpoint."""
    city: Optional[str] = None
    vintage: Optional[str] = "2022"
    format: str = "geojson"


@router.get("/summary")
async def get_tract_summary(
    city: Optional[str] = Query(None, description="City name filter"),
    vintage: Optional[str] = Query("2022", description="Data vintage year"),
    format: str = Query("geojson", description="Response format (geojson/topojson)")
):
    """
    Get tract summaries with walkability/bikeability metrics.
    
    Returns GeoJSON or TopoJSON with tract geometries and computed indices.
    """
    # TODO: Implement Athena query to get tract data
    return {
        "type": "FeatureCollection",
        "features": [],
        "metadata": {
            "city": city,
            "vintage": vintage,
            "format": format,
            "count": 0
        }
    }
