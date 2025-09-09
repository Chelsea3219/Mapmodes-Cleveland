"""
Scatter plot data endpoints.
"""

from typing import Optional
from fastapi import APIRouter, Query

router = APIRouter()


@router.get("")
async def get_scatter_data(
    city: Optional[str] = Query(None, description="City name filter"),
    x_metric: str = Query(..., description="X-axis metric name"),
    y_metric: str = Query(..., description="Y-axis metric name")
):
    """
    Get scatter plot data for correlation analysis.
    
    Returns data points and correlation statistics for two metrics.
    """
    # TODO: Implement Athena query for scatter plot data
    return {
        "data": [],
        "correlation": {
            "r": 0.0,
            "r_squared": 0.0,
            "p_value": 0.0
        },
        "metadata": {
            "city": city,
            "x_metric": x_metric,
            "y_metric": y_metric,
            "count": 0
        }
    }
