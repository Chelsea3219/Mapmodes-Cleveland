"""
Enhanced Walk Score Service with Full Street Geometries.

This version fetches complete OSM way geometries from Overpass API
to ensure perfect alignment with Mapbox's base map streets.
"""

import logging
from typing import Any

import boto3
import numpy as np
import pandas as pd
import requests
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)


class WalkScoreService:
    """Service for querying walk score data with full street geometries."""

    def __init__(self, s3_bucket: str = "mapsmodes-dev-curated-data"):
        """Initialize the walk score service."""
        self.s3_bucket = s3_bucket
        self.s3_client = boto3.client("s3")
        self._walk_scores_df: pd.DataFrame | None = None
        self._street_segments_df: pd.DataFrame | None = None

    def _load_walk_scores(self) -> pd.DataFrame:
        """Load walk scores from S3 or local cache."""
        if self._walk_scores_df is not None:
            return self._walk_scores_df

        try:
            s3_key = "walk_scores/cle_walk_scores.csv"
            obj = self.s3_client.get_object(Bucket=self.s3_bucket, Key=s3_key)
            self._walk_scores_df = pd.read_csv(obj["Body"])
            logger.info(f"Loaded {len(self._walk_scores_df)} walk scores from S3")
        except ClientError as e:
            logger.warning(f"Could not load from S3: {e}. Using empty dataframe.")
            self._walk_scores_df = pd.DataFrame(columns=["id", "lon", "lat", "score"])

        return self._walk_scores_df

    def _load_street_segments(self) -> pd.DataFrame:
        """Load street segments from S3 or local cache."""
        if self._street_segments_df is not None:
            return self._street_segments_df

        try:
            s3_key = "walk_scores/street_segments.csv"
            obj = self.s3_client.get_object(Bucket=self.s3_bucket, Key=s3_key)
            self._street_segments_df = pd.read_csv(obj["Body"])
            logger.info(
                f"Loaded {len(self._street_segments_df)} street segments from S3"
            )
        except ClientError as e:
            logger.warning(f"Could not load from S3: {e}. Using empty dataframe.")
            self._street_segments_df = pd.DataFrame(
                columns=["street_name", "id_start", "id_end", "distance_m"]
            )

        return self._street_segments_df

    def get_street_segments_in_bbox(
        self,
        min_lng: float,
        min_lat: float,
        max_lng: float,
        max_lat: float,
        use_full_geometry: bool = True,
    ) -> list[dict[str, Any]]:
        """
        Get street segments within a bounding box with their walk scores.

        ENHANCED APPROACH:
        1. Load street_segments.csv to know which nodes are connected by streets
        2. If use_full_geometry=True: Query Overpass for full OSM way geometries
        3. Match walk scores to the segments
        4. Return GeoJSON with either full geometry or simple 2-point lines

        This ensures perfect alignment with Mapbox base map when full geometry is used.

        Args:
            min_lng, min_lat, max_lng, max_lat: Bounding box
            use_full_geometry: If True, fetch full street curves from Overpass (slower but accurate)
                              If False, use simple 2-point lines (faster but less accurate)
        """
        df = self._load_walk_scores()
        segments_df = self._load_street_segments()

        if df.empty or segments_df.empty:
            return []

        # Filter walk score nodes to bbox
        mask = (
            (df["lat"] >= min_lat)
            & (df["lat"] <= max_lat)
            & (df["lon"] >= min_lng)
            & (df["lon"] <= max_lng)
        )

        nodes_in_bbox = df[mask]
        logger.info(f"Found {len(nodes_in_bbox)} walk score nodes in bbox")

        if nodes_in_bbox.empty:
            return []

        # Filter to segments where BOTH endpoints are in bbox
        bbox_node_ids = set(nodes_in_bbox["id"])
        segments_df = segments_df[
            segments_df["id_start"].isin(bbox_node_ids)
            & segments_df["id_end"].isin(bbox_node_ids)
        ].copy()

        logger.info(f"Found {len(segments_df)} street segments in bbox")

        if segments_df.empty:
            return []

        # Create lookup for node data
        node_data_raw = df.set_index("id")[["lon", "lat", "score"]].to_dict("index")
        node_data: dict[str, Any] = {str(k): v for k, v in node_data_raw.items()}

        if use_full_geometry:
            # Get unique OSM way IDs from the segments
            # Note: You'd need to add osm_way_id to your street_segments.csv
            # For now, we'll query by node pairs
            return self._get_segments_with_overpass(
                segments_df, node_data, min_lat, min_lng, max_lat, max_lng
            )
        else:
            # Simple 2-point lines (current implementation)
            return self._get_simple_segments(segments_df, node_data)

    def _get_simple_segments(
        self, segments_df: pd.DataFrame, node_data: dict[str, Any]
    ) -> list[dict[str, Any]]:
        """Create simple 2-point LineStrings (fast but not perfectly aligned)."""
        features = []

        for _, row in segments_df.iterrows():
            start_id = row["id_start"]
            end_id = row["id_end"]

            start_node = node_data.get(start_id)
            end_node = node_data.get(end_id)

            if not start_node or not end_node:
                continue

            avg_score = (start_node["score"] + end_node["score"]) / 2

            features.append(
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "LineString",
                        "coordinates": [
                            [float(start_node["lon"]), float(start_node["lat"])],
                            [float(end_node["lon"]), float(end_node["lat"])],
                        ],
                    },
                    "properties": {
                        "street_name": str(row.get("street_name", "Unknown")),
                        "walk_score": float(avg_score),
                        "distance_m": float(row.get("distance_m", 0)),
                        "start_id": int(start_id),
                        "end_id": int(end_id),
                        "start_score": float(start_node["score"]),
                        "end_score": float(end_node["score"]),
                        "intensity": float(min(avg_score / 500, 1.0)),
                        "source": "street_segments_simple",
                    },
                }
            )

        return features

    def _get_segments_with_overpass(
        self,
        segments_df: pd.DataFrame,
        node_data: dict[str, Any],
        min_lat: float,
        min_lng: float,
        max_lat: float,
        max_lng: float,
    ) -> list[dict[str, Any]]:
        """
        Fetch full OSM way geometries from Overpass API for perfect alignment.

        Strategy:
        1. Batch segments by unique node pairs
        2. Query Overpass for ways connecting each pair
        3. Return full street geometries with walk scores
        """
        # Limit segments to avoid timeout (Overpass has strict limits)
        MAX_SEGMENTS = 500

        if len(segments_df) > MAX_SEGMENTS:
            logger.warning(
                f"Too many segments ({len(segments_df)}), limiting to {MAX_SEGMENTS}"
            )
            # Prioritize highest scoring segments
            segments_df["avg_score"] = segments_df.apply(
                lambda row: (
                    node_data.get(row["id_start"], {}).get("score", 0)
                    + node_data.get(row["id_end"], {}).get("score", 0)
                )
                / 2,
                axis=1,
            )
            segments_df = segments_df.nlargest(MAX_SEGMENTS, "avg_score")

        # Collect all unique node IDs
        node_ids = set(
            segments_df["id_start"].tolist() + segments_df["id_end"].tolist()
        )

        # Query Overpass for ways containing these nodes
        logger.info(f"Querying Overpass API for ways with {len(node_ids)} nodes")
        ways_data = self._query_overpass_ways(
            list(node_ids), min_lat, min_lng, max_lat, max_lng
        )

        if not ways_data:
            logger.warning("Overpass failed, falling back to simple segments")
            return self._get_simple_segments(segments_df, node_data)

        # Create lookup: (start_id, end_id) -> way geometry
        way_lookup = self._build_way_lookup(ways_data, segments_df)

        # Build features with full geometries
        features = []
        for _, row in segments_df.iterrows():
            start_id = row["id_start"]
            end_id = row["id_end"]

            start_node = node_data.get(start_id)
            end_node = node_data.get(end_id)

            if not start_node or not end_node:
                continue

            avg_score = (start_node["score"] + end_node["score"]) / 2

            # Try to find full geometry from Overpass
            way_geom = way_lookup.get((start_id, end_id))

            if way_geom:
                # Use full OSM geometry
                coordinates = way_geom["coordinates"]
                source = "overpass_full_geometry"
            else:
                # Fallback to simple line
                coordinates = [
                    [float(start_node["lon"]), float(start_node["lat"])],
                    [float(end_node["lon"]), float(end_node["lat"])],
                ]
                source = "street_segments_fallback"

            features.append(
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "LineString",
                        "coordinates": coordinates,
                    },
                    "properties": {
                        "street_name": str(row.get("street_name", "Unknown")),
                        "walk_score": float(avg_score),
                        "distance_m": float(row.get("distance_m", 0)),
                        "start_id": int(start_id),
                        "end_id": int(end_id),
                        "start_score": float(start_node["score"]),
                        "end_score": float(end_node["score"]),
                        "intensity": float(min(avg_score / 500, 1.0)),
                        "source": source,
                        "geometry_points": len(coordinates),
                    },
                }
            )

        # Count features with full overpass geometry
        overpass_count = 0
        for f in features:
            props = f.get("properties", {})  # type: ignore
            source = props.get("source", "")  # type: ignore
            if "overpass" in str(source):
                overpass_count += 1

        logger.info(
            f"Returned {len(features)} segments ({overpass_count} with full geometry)"
        )
        return features

    def _query_overpass_ways(
        self,
        node_ids: list[int],
        min_lat: float,
        min_lng: float,
        max_lat: float,
        max_lng: float,
    ) -> list[dict[str, Any]]:
        """Query Overpass API for OSM ways containing the given nodes."""
        node_set = ",".join(
            [str(nid) for nid in node_ids[:1000]]
        )  # Limit to 1000 nodes

        # Query for ways that contain any of our nodes
        overpass_query = f"""
        [out:json][timeout:25];
        (
          node(id:{node_set});
          way(bn)({min_lat},{min_lng},{max_lat},{max_lng})["highway"];
        );
        out geom;
        """

        try:
            overpass_url = "https://overpass-api.de/api/interpreter"
            response = requests.post(
                overpass_url, data={"data": overpass_query}, timeout=30
            )
            response.raise_for_status()

            data = response.json()
            ways = [
                elem for elem in data.get("elements", []) if elem.get("type") == "way"
            ]

            logger.info(f"Overpass returned {len(ways)} ways")
            return ways

        except Exception as e:
            logger.error(f"Overpass API error: {e}")
            return []

    def _build_way_lookup(
        self, ways_data: list[dict[str, Any]], segments_df: pd.DataFrame
    ) -> dict[tuple[int, int], dict[str, Any]]:
        """
        Build lookup from (node_start, node_end) -> way geometry.

        For each way, check if it contains any of our segment endpoints.
        """
        lookup: dict[tuple[int, int], dict[str, Any]] = {}

        for way in ways_data:
            way_nodes = way.get("nodes", [])
            way_geom = way.get("geometry", [])

            if len(way_geom) < 2:
                continue

            # Convert geometry to coordinate list
            coords = [[pt["lon"], pt["lat"]] for pt in way_geom]

            # Check each segment to see if this way connects its endpoints
            for _, seg in segments_df.iterrows():
                start_id = seg["id_start"]
                end_id = seg["id_end"]

                # Check if both nodes are in this way
                if start_id in way_nodes and end_id in way_nodes:
                    start_idx = way_nodes.index(start_id)
                    end_idx = way_nodes.index(end_id)

                    # Extract sub-geometry between start and end
                    if start_idx < end_idx:
                        segment_coords = coords[start_idx : end_idx + 1]
                    else:
                        segment_coords = coords[end_idx : start_idx + 1]
                        segment_coords.reverse()

                    if len(segment_coords) >= 2:
                        lookup[(start_id, end_id)] = {
                            "coordinates": segment_coords,
                            "osm_way_id": way.get("id"),
                        }

        logger.info(f"Mapped {len(lookup)} segments to full OSM geometries")
        return lookup

    def get_scores_in_bbox(
        self, min_lng: float, min_lat: float, max_lng: float, max_lat: float
    ) -> list[dict[str, Any]]:
        """Get individual walk score points within a bounding box."""
        df = self._load_walk_scores()

        if df.empty:
            return []

        # Filter to bbox
        mask = (
            (df["lat"] >= min_lat)
            & (df["lat"] <= max_lat)
            & (df["lon"] >= min_lng)
            & (df["lon"] <= max_lng)
        )

        points = df[mask].to_dict("records")
        return [
            {
                "id": int(p["id"]),
                "lon": float(p["lon"]),
                "lat": float(p["lat"]),
                "score": float(p["score"]),
            }
            for p in points
        ]

    def get_score_by_coordinates(
        self, lat: float, lng: float, radius_meters: float = 1000
    ) -> dict[str, Any]:
        """
        Get walk score for a specific coordinate by finding the nearest data point.

        Args:
            lat: Latitude
            lng: Longitude
            radius_meters: Search radius in meters

        Returns:
            Dictionary with score, nearest point info, and distance
        """
        df = self._load_walk_scores()

        if df.empty:
            return {
                "score": None,
                "message": "No walk score data available",
                "nearest_point": None,
                "distance_meters": None,
            }

        # Calculate distances to all points
        distances = self._haversine_distance(lat, lng, df["lat"], df["lon"])

        # Find nearest point
        min_idx_raw = distances.idxmin()
        if not isinstance(min_idx_raw, int):
            min_idx_raw = int(min_idx_raw)
        min_idx: int = min_idx_raw
        min_distance = float(distances.iloc[min_idx])

        if min_distance > radius_meters:
            return {
                "score": None,
                "message": f"No data within {radius_meters}m. Nearest point is {min_distance:.0f}m away",
                "nearest_point": {
                    "id": int(df.iloc[min_idx]["id"]),
                    "lat": float(df.iloc[min_idx]["lat"]),
                    "lon": float(df.iloc[min_idx]["lon"]),
                },
                "distance_meters": float(min_distance),
            }

        nearest_point = df.iloc[min_idx]
        return {
            "score": float(nearest_point["score"]),
            "message": "Success",
            "nearest_point": {
                "id": int(nearest_point["id"]),
                "lat": float(nearest_point["lat"]),
                "lon": float(nearest_point["lon"]),
            },
            "distance_meters": float(min_distance),
        }

    @staticmethod
    def _haversine_distance(
        lat1: float, lon1: float, lat2: pd.Series, lon2: pd.Series  # type: ignore
    ) -> pd.Series:  # type: ignore
        """Calculate Haversine distance in meters."""
        R = 6371000
        lat1_rad = np.radians(lat1)
        lon1_rad = np.radians(lon1)
        lat2_rad = np.radians(lat2)
        lon2_rad = np.radians(lon2)

        dlat = lat2_rad - lat1_rad
        dlon = lon2_rad - lon1_rad

        a = (
            np.sin(dlat / 2) ** 2
            + np.cos(lat1_rad) * np.cos(lat2_rad) * np.sin(dlon / 2) ** 2
        )
        c = 2 * np.arcsin(np.sqrt(a))
        distance: pd.Series = R * c  # type: ignore

        return distance
