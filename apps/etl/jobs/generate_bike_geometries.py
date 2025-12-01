"""
Pre-compute full OSM bike path geometries for bike score visualization.

This ETL job fetches complete OSM way geometries for bike paths and stores them in S3,
eliminating the need for slow real-time Overpass API calls.

Similar to generate_street_geometries.py but focused on bike infrastructure:
- Dedicated bike paths (cycleway=track)
- Bike lanes (cycleway=lane)
- Shared bike lanes (cycleway=shared_lane)
- Bike-friendly streets

Usage:
    python generate_bike_geometries.py --input bike_segments.csv --output bike_geometries.csv
"""

import argparse
import json
import logging
import os
import time
from typing import Any

import boto3
import pandas as pd
import requests
from botocore.exceptions import ClientError

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class BikeGeometryGenerator:
    """Generate and store full OSM bike path geometries."""

    def __init__(
        self,
        s3_bucket: str = "mapsmodes-dev-curated-data",
        overpass_url: str = "https://overpass-api.de/api/interpreter",
    ):
        self.s3_bucket = s3_bucket
        self.s3_client = boto3.client("s3")
        self.overpass_url = overpass_url
        self.request_delay = 2  # seconds between Overpass requests

    def load_bike_segments(self, file_path: str) -> pd.DataFrame:
        """Load bike segments CSV."""
        if file_path.startswith("s3://"):
            # Load from S3
            bucket, key = file_path.replace("s3://", "").split("/", 1)
            obj = self.s3_client.get_object(Bucket=bucket, Key=key)
            df = pd.read_csv(obj["Body"])
        else:
            # Load from local file
            df = pd.read_csv(file_path)

        logger.info(f"Loaded {len(df)} bike segments")
        return df

    def query_overpass_batch(
        self, node_ids: list[int], bbox: tuple[float, float, float, float]
    ) -> list[dict[str, Any]]:
        """
        Query Overpass API for bike-related ways containing the given nodes.

        Args:
            node_ids: List of OSM node IDs
            bbox: (min_lat, min_lng, max_lat, max_lng)

        Returns:
            List of OSM way elements with full geometry
        """
        min_lat, min_lng, max_lat, max_lng = bbox

        # Limit to 1000 nodes per query
        node_set = ",".join([str(nid) for nid in node_ids[:1000]])

        # Query for ways with bike infrastructure
        # This includes: bike lanes, bike paths, and bike-friendly streets
        overpass_query = f"""
        [out:json][timeout:60];
        (
          node(id:{node_set});
          way(bn)({min_lat},{min_lng},{max_lat},{max_lng})["highway"];
        );
        out geom;
        """

        try:
            logger.info(f"Querying Overpass for {len(node_ids[:1000])} bike nodes...")
            response = requests.post(
                self.overpass_url, data={"data": overpass_query}, timeout=90
            )
            response.raise_for_status()

            data = response.json()
            ways = [
                elem for elem in data.get("elements", []) if elem.get("type") == "way"
            ]

            logger.info(f"Overpass returned {len(ways)} bike-related ways")
            return ways

        except requests.exceptions.RequestException as e:
            logger.error(f"Overpass API error: {e}")
            return []

    def build_geometry_lookup(
        self,
        ways_data: list[dict[str, Any]],
        segments_df: pd.DataFrame,
    ) -> pd.DataFrame:
        """
        Build a dataframe mapping each bike segment to its full OSM geometry.

        Returns:
            DataFrame with columns: id_start, id_end, geometry_json, osm_way_id, 
                                   num_points, bike_infrastructure_type
        """
        geometry_records = []
        
        # Build a set of (start_id, end_id) tuples for faster lookup
        segment_pairs = set(zip(segments_df["id_start"], segments_df["id_end"]))
        
        logger.info(f"Building bike geometry lookup for {len(segment_pairs)} segment pairs from {len(ways_data)} ways")

        for idx, way in enumerate(ways_data):
            if idx % 1000 == 0 and idx > 0:
                logger.info(f"Processed {idx}/{len(ways_data)} ways, found {len(geometry_records)} geometries")
                
            way_nodes = way.get("nodes", [])
            way_geom = way.get("geometry", [])
            way_id = way.get("id")
            way_tags = way.get("tags", {})

            if len(way_geom) < 2 or len(way_nodes) < 2:
                continue

            # Determine bike infrastructure type
            bike_type = self._classify_bike_infrastructure(way_tags)

            # Convert geometry to coordinate list
            coords = [[pt["lon"], pt["lat"]] for pt in way_geom]
            
            # Convert way_nodes to set for O(1) lookup
            way_nodes_set = set(way_nodes)

            # Only check segments where both nodes might be in this way
            for start_id, end_id in segment_pairs:
                # Quick check if both nodes are in this way
                if start_id in way_nodes_set and end_id in way_nodes_set:
                    try:
                        start_idx = way_nodes.index(start_id)
                        end_idx = way_nodes.index(end_id)

                        # Extract sub-geometry between start and end
                        if start_idx < end_idx:
                            segment_coords = coords[start_idx : end_idx + 1]
                        else:
                            segment_coords = coords[end_idx : start_idx + 1]
                            segment_coords.reverse()

                        if len(segment_coords) >= 2:
                            geometry_records.append(
                                {
                                    "id_start": start_id,
                                    "id_end": end_id,
                                    "geometry_json": json.dumps(segment_coords),
                                    "osm_way_id": way_id,
                                    "num_points": len(segment_coords),
                                    "bike_infra_type": bike_type,
                                }
                            )
                    except ValueError:
                        # Node not found in way_nodes list
                        continue

        geometry_df = pd.DataFrame(geometry_records)
        logger.info(f"Mapped {len(geometry_df)} bike segments to OSM geometries")
        
        # Log infrastructure type distribution
        if not geometry_df.empty and "bike_infra_type" in geometry_df.columns:
            type_counts = geometry_df["bike_infra_type"].value_counts()
            logger.info(f"Bike infrastructure types: {type_counts.to_dict()}")
        
        return geometry_df

    def _classify_bike_infrastructure(self, tags: dict[str, str]) -> str:
        """
        Classify bike infrastructure type from OSM tags.
        
        Returns one of: protected_lane, bike_lane, shared_lane, bike_path, bike_friendly, none
        """
        cycleway = tags.get("cycleway", "")
        highway = tags.get("highway", "")
        bicycle = tags.get("bicycle", "")
        
        # Protected bike lane
        if cycleway in ["track", "opposite_track"]:
            return "protected_lane"
        
        # Standard bike lane
        if cycleway in ["lane", "opposite_lane"]:
            return "bike_lane"
        
        # Shared lane
        if cycleway in ["shared_lane", "shared", "share_busway"]:
            return "shared_lane"
        
        # Dedicated bike path
        if highway == "cycleway":
            return "bike_path"
        
        # Bike-friendly streets
        if highway in ["residential", "tertiary", "secondary"] and bicycle != "no":
            return "bike_friendly"
        
        return "none"

    def generate_geometries(
        self, segments_df: pd.DataFrame, bbox: tuple[float, float, float, float]
    ) -> pd.DataFrame:
        """
        Generate full geometries for all bike segments.

        Args:
            segments_df: DataFrame with bike segments
            bbox: Bounding box (min_lat, min_lng, max_lat, max_lng)

        Returns:
            DataFrame with geometry data for each segment
        """
        # Get all unique node IDs
        all_node_ids = set(
            segments_df["id_start"].tolist() + segments_df["id_end"].tolist()
        )
        all_node_ids_list = list(all_node_ids)

        logger.info(f"Processing {len(all_node_ids)} unique bike network nodes")

        # Query Overpass in batches to avoid timeouts
        BATCH_SIZE = 500
        all_ways = []

        for i in range(0, len(all_node_ids_list), BATCH_SIZE):
            batch = all_node_ids_list[i : i + BATCH_SIZE]
            logger.info(
                f"Processing batch {i // BATCH_SIZE + 1}/{(len(all_node_ids_list) + BATCH_SIZE - 1) // BATCH_SIZE}"
            )

            ways = self.query_overpass_batch(batch, bbox)
            all_ways.extend(ways)

            # Respect Overpass rate limits
            if i + BATCH_SIZE < len(all_node_ids_list):
                logger.info(f"Waiting {self.request_delay}s before next request...")
                time.sleep(self.request_delay)

        # Build geometry lookup
        geometry_df = self.build_geometry_lookup(all_ways, segments_df)

        return geometry_df

    def save_geometries(self, geometry_df: pd.DataFrame, output_path: str) -> None:
        """Save geometries to CSV (local or S3)."""
        if output_path.startswith("s3://"):
            # Save to S3
            bucket, key = output_path.replace("s3://", "").split("/", 1)

            csv_buffer = geometry_df.to_csv(index=False)
            self.s3_client.put_object(
                Bucket=bucket, Key=key, Body=csv_buffer.encode("utf-8")
            )
            logger.info(f"Saved {len(geometry_df)} bike geometries to {output_path}")
        else:
            # Save locally
            geometry_df.to_csv(output_path, index=False)
            logger.info(f"Saved {len(geometry_df)} bike geometries to {output_path}")

    def merge_with_segments(
        self, segments_df: pd.DataFrame, geometry_df: pd.DataFrame
    ) -> pd.DataFrame:
        """
        Merge bike segments with their geometries.

        Returns enhanced bike segments DataFrame with geometry_json column.
        """
        merged = segments_df.merge(
            geometry_df[["id_start", "id_end", "geometry_json", "osm_way_id", "bike_infra_type"]],
            on=["id_start", "id_end"],
            how="left",
        )

        logger.info(
            f"Merged bike segments: {len(merged)} total, "
            f"{merged['geometry_json'].notna().sum()} with full geometry"
        )

        return merged


def lambda_handler(event, context):
    """AWS Lambda handler."""
    try:
        logger.info("Starting bike geometry generation (Lambda)")

        # Extract parameters
        input_path = event.get(
            "input_path", "s3://mapsmodes-dev-curated-data/bike_scores/bike_segments.csv"
        )
        output_path = event.get(
            "output_path",
            "s3://mapsmodes-dev-curated-data/bike_scores/bike_geometries.csv",
        )

        # Cleveland bounding box
        bbox = (
            41.390159,
            -81.879688,
            41.602029,
            -81.538086,
        )  # min_lat, min_lng, max_lat, max_lng

        generator = BikeGeometryGenerator()

        # Load bike segments
        segments_df = generator.load_bike_segments(input_path)

        # Generate geometries
        geometry_df = generator.generate_geometries(segments_df, bbox)

        # Save geometries
        generator.save_geometries(geometry_df, output_path)

        # Optionally merge and save enhanced segments
        enhanced_output = output_path.replace(
            "bike_geometries.csv", "bike_segments_enhanced.csv"
        )
        enhanced_df = generator.merge_with_segments(segments_df, geometry_df)
        generator.save_geometries(enhanced_df, enhanced_output)

        return {
            "statusCode": 200,
            "body": json.dumps(
                {
                    "message": "Bike geometry generation complete",
                    "segments_processed": len(segments_df),
                    "geometries_generated": len(geometry_df),
                    "coverage_pct": round(
                        100 * len(geometry_df) / len(segments_df), 2
                    ),
                }
            ),
        }

    except Exception as e:
        logger.error(f"Bike geometry generation failed: {str(e)}")
        return {
            "statusCode": 500,
            "body": json.dumps(
                {"error": "Bike geometry generation failed", "message": str(e)}
            ),
        }


def main():
    """Main ETL execution for direct invocation."""
    parser = argparse.ArgumentParser(
        description="Generate full OSM bike path geometries"
    )
    parser.add_argument(
        "--input",
        default="bike_segments.csv",
        help="Input bike segments CSV path (local or s3://)",
    )
    parser.add_argument(
        "--output",
        default="bike_geometries.csv",
        help="Output bike geometries CSV path (local or s3://)",
    )
    parser.add_argument(
        "--bbox",
        nargs=4,
        type=float,
        default=[41.390159, -81.879688, 41.602029, -81.538086],
        help="Bounding box: min_lat min_lng max_lat max_lng",
    )

    args = parser.parse_args()

    logger.info("Starting bike geometry generation")

    generator = BikeGeometryGenerator()

    # Load bike segments
    segments_df = generator.load_bike_segments(args.input)

    # Generate geometries
    bbox = tuple(args.bbox)  # type: ignore
    geometry_df = generator.generate_geometries(segments_df, bbox)

    # Save geometries
    generator.save_geometries(geometry_df, args.output)

    # Save enhanced segments (with geometry embedded)
    enhanced_output = args.output.replace(
        "bike_geometries.csv", "bike_segments_enhanced.csv"
    )
    enhanced_df = generator.merge_with_segments(segments_df, geometry_df)
    generator.save_geometries(enhanced_df, enhanced_output)

    logger.info("Bike geometry generation complete")
    logger.info(
        f"Coverage: {100 * len(geometry_df) / len(segments_df):.1f}% of bike segments have full geometry"
    )


if __name__ == "__main__":
    main()
