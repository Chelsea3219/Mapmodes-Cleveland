"""
Aggregate walkability and bikeability indices.

Combines ACS and OSM data to calculate tract-level accessibility metrics.
"""

import json
import logging
import os
from typing import Any

import boto3
import pandas as pd
from dotenv import load_dotenv

load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class IndicesAggregator:
    """Handles calculation of walkability/bikeability indices."""

    def __init__(self):
        self.s3_raw_bucket = os.getenv("S3_RAW_BUCKET", "mapsmodes-raw-data")
        self.s3_curated_bucket = os.getenv(
            "S3_CURATED_BUCKET", "mapsmodes-curated-data"
        )
        self.s3_client = boto3.client("s3")

    def load_acs_data(self, year: int = 2022) -> pd.DataFrame:
        """Load ACS data from S3."""
        logger.info(f"Loading ACS data for {year}")

        # TODO: Implement S3 data loading
        # s3_key = f"acs/{year}/acs_tract_data_{year}.parquet"

        # Placeholder data
        return pd.DataFrame(
            {
                "GEOID": [],
                "total_population": [],
                "median_income": [],
                "commute_walk": [],
                "commute_bike": [],
                "commute_transit": [],
            }
        )

    def load_osm_data(self, city: str) -> dict[str, dict[str, Any]]:
        """Load OSM data from S3."""
        logger.info(f"Loading OSM data for {city}")

        # TODO: Implement S3 data loading
        # streets_key = f"osm/{city}/streets.json"
        # pois_key = f"osm/{city}/pois.json"

        # Placeholder data
        return {"streets": {"features": []}, "pois": {"features": []}}

    def calculate_walkability_index(
        self, tract_data: pd.DataFrame, osm_data: dict[str, dict[str, Any]]
    ) -> pd.DataFrame:
        """Calculate walkability index for each tract."""
        logger.info("Calculating walkability indices")

        # TODO: Implement walkability calculation
        # Factors:
        # - Street density and connectivity
        # - POI accessibility (restaurants, shops, services)
        # - Block length and intersection density
        # - Population density

        tract_data["walk_score"] = 0.0
        return tract_data

    def calculate_bikeability_index(
        self, tract_data: pd.DataFrame, osm_data: dict[str, dict[str, Any]]
    ) -> pd.DataFrame:
        """Calculate bikeability index for each tract."""
        logger.info("Calculating bikeability indices")

        # Bike score calculation factors:
        # 1. Bike lane density and quality (from OSM data)
        # 2. Network connectivity (intersection density)
        # 3. Slope/elevation (flatter is better for biking)
        # 4. Amenity accessibility (destinations within bike distance)
        # 5. Traffic safety (speed limits, traffic volume)
        
        # For each tract, calculate component scores
        for idx, row in tract_data.iterrows():
            geoid = row.get("GEOID")
            
            # Component 1: Bike infrastructure score (0-100)
            # Count bike lanes, protected lanes, and bike paths in tract
            bike_infra_score = self._calculate_bike_infrastructure(geoid, osm_data)
            
            # Component 2: Network connectivity (0-100)
            # Higher intersection density = better bike network
            connectivity_score = self._calculate_bike_connectivity(geoid, osm_data)
            
            # Component 3: Terrain suitability (0-100)
            # Flatter terrain = higher score
            terrain_score = self._calculate_terrain_suitability(geoid)
            
            # Component 4: Destination accessibility (0-100)
            # Access to amenities within biking distance
            accessibility_score = self._calculate_bike_accessibility(geoid, osm_data)
            
            # Weighted average of components
            # Weights: 35% infrastructure, 25% connectivity, 15% terrain, 25% accessibility
            tract_data.loc[idx, "bike_score"] = (
                0.35 * bike_infra_score +
                0.25 * connectivity_score +
                0.15 * terrain_score +
                0.25 * accessibility_score
            )
            
            # Store component scores for analysis
            tract_data.loc[idx, "bike_infra_score"] = bike_infra_score
            tract_data.loc[idx, "bike_connectivity_score"] = connectivity_score
            tract_data.loc[idx, "bike_terrain_score"] = terrain_score
            tract_data.loc[idx, "bike_accessibility_score"] = accessibility_score
        
        logger.info(
            f"Bike score statistics: "
            f"mean={tract_data['bike_score'].mean():.1f}, "
            f"min={tract_data['bike_score'].min():.1f}, "
            f"max={tract_data['bike_score'].max():.1f}"
        )

        return tract_data
    
    def _calculate_bike_infrastructure(
        self, geoid: str, osm_data: dict[str, dict[str, Any]]
    ) -> float:
        """Calculate bike infrastructure score for a tract."""
        # TODO: Implement using OSM bike lane data
        # Count:
        # - Protected bike lanes (cycleway:track): 3 points per mile
        # - Standard bike lanes (cycleway:lane): 2 points per mile
        # - Shared lanes (cycleway:shared_lane): 1 point per mile
        # Normalize to 0-100 scale
        return 50.0  # Placeholder
    
    def _calculate_bike_connectivity(
        self, geoid: str, osm_data: dict[str, dict[str, Any]]
    ) -> float:
        """Calculate bike network connectivity for a tract."""
        # TODO: Implement using OSM street network
        # Measure:
        # - Intersection density (more intersections = more route options)
        # - Network completeness (connected vs fragmented)
        # - Average block length (shorter = more flexible routing)
        return 50.0  # Placeholder
    
    def _calculate_terrain_suitability(self, geoid: str) -> float:
        """Calculate terrain suitability for biking."""
        # TODO: Implement using elevation data
        # Cleveland has varied terrain - some areas flat, some hilly
        # Score based on average slope:
        # - 0-2% slope: 100 points (excellent)
        # - 2-5% slope: 75 points (good)
        # - 5-8% slope: 50 points (moderate)
        # - 8%+ slope: 25 points (challenging)
        return 70.0  # Placeholder - Cleveland is moderately hilly
    
    def _calculate_bike_accessibility(
        self, geoid: str, osm_data: dict[str, dict[str, Any]]
    ) -> float:
        """Calculate accessibility to destinations by bike."""
        # TODO: Implement using POI data
        # Count amenities within 2 miles (comfortable bike distance):
        # - Grocery stores, restaurants
        # - Parks and recreation
        # - Schools, libraries
        # - Employment centers
        # Weight by distance (closer = better)
        return 60.0  # Placeholder

        tract_data["bike_score"] = 0.0
        return tract_data

    def calculate_transit_index(
        self, tract_data: pd.DataFrame, osm_data: dict[str, dict[str, Any]]
    ) -> pd.DataFrame:
        """Calculate transit accessibility index for each tract."""
        logger.info("Calculating transit accessibility indices")

        # TODO: Implement transit accessibility calculation
        # Factors:
        # - Transit stop density
        # - Service frequency
        # - Network connectivity
        # - Access to employment centers

        tract_data["transit_score"] = 0.0
        return tract_data

    def aggregate_indices(
        self, city: str = "Cleveland", year: int = 2022
    ) -> pd.DataFrame:
        """Main aggregation process."""
        # Load source data
        acs_data = self.load_acs_data(year)
        osm_data = self.load_osm_data(city)

        # Calculate indices
        tract_data = acs_data.copy()
        tract_data = self.calculate_walkability_index(tract_data, osm_data)
        tract_data = self.calculate_bikeability_index(tract_data, osm_data)
        tract_data = self.calculate_transit_index(tract_data, osm_data)

        # Add metadata
        tract_data["city"] = city
        tract_data["vintage"] = year
        tract_data["processed_at"] = pd.Timestamp.now()

        return tract_data

    def upload_results(self, data: pd.DataFrame, city: str, year: int) -> str:
        """Upload aggregated results to S3."""
        s3_key = f"indices/{city.lower()}/{year}/tract_indices_{year}.parquet"

        # TODO: Implement S3 upload
        logger.info(f"Uploading results to s3://{self.s3_curated_bucket}/{s3_key}")

        return s3_key


def lambda_handler(event, context):
    """AWS Lambda handler for index aggregation."""
    try:
        logger.info("Starting index aggregation (Lambda)")

        # Extract parameters from event
        city = event.get("city", "Cleveland")
        year = event.get("year", 2022)

        aggregator = IndicesAggregator()

        # Aggregate indices
        results = aggregator.aggregate_indices(city, year)

        # Upload results
        s3_key = aggregator.upload_results(results, city, year)

        result = {
            "statusCode": 200,
            "body": json.dumps(
                {
                    "message": "Index aggregation complete",
                    "city": city,
                    "year": year,
                    "s3_key": s3_key,
                    "records_processed": len(results),
                }
            ),
        }

        logger.info(f"Index aggregation complete. Results uploaded to: {s3_key}")
        return result

    except Exception as e:
        logger.error(f"Index aggregation failed: {str(e)}")
        return {
            "statusCode": 500,
            "body": json.dumps(
                {"error": "Index aggregation failed", "message": str(e)}
            ),
        }


def main():
    """Main ETL execution for direct invocation."""
    logger.info("Starting index aggregation")

    aggregator = IndicesAggregator()

    # Aggregate indices
    results = aggregator.aggregate_indices()

    # Upload results
    s3_key = aggregator.upload_results(results, "Cleveland", 2022)

    logger.info(f"Index aggregation complete. Results uploaded to: {s3_key}")


if __name__ == "__main__":
    main()
