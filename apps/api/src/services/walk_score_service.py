"""
Optimized Walk Score Service with Pre-computed Street Geometries.

This version loads pre-computed OSM way geometries from S3 for perfect
alignment with Mapbox's base map streets - WITHOUT slow real-time API calls.

Pre-computed geometries are generated via ETL job: generate_street_geometries.py
"""

import logging
from typing import Any

import boto3
import numpy as np
import pandas as pd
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
        self._street_geometries_df: pd.DataFrame | None = None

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

    def _load_street_geometries(self) -> pd.DataFrame:
        """Load pre-computed street geometries from S3."""
        if self._street_geometries_df is not None:
            return self._street_geometries_df

        try:
            s3_key = "walk_scores/street_geometries.csv"
            obj = self.s3_client.get_object(Bucket=self.s3_bucket, Key=s3_key)
            self._street_geometries_df = pd.read_csv(obj["Body"])
            logger.info(
                f"Loaded {len(self._street_geometries_df)} pre-computed street geometries from S3"
            )
        except ClientError as e:
            logger.warning(
                f"Could not load geometries from S3: {e}. Full geometry mode will be disabled."
            )
            self._street_geometries_df = pd.DataFrame(
                columns=["id_start", "id_end", "geometry_json", "osm_way_id"]
            )

        return self._street_geometries_df

    def _calculate_bbox_area(
        self, min_lng: float, min_lat: float, max_lng: float, max_lat: float
    ) -> float:
        """Calculate approximate area of bounding box in square degrees."""
        return (max_lng - min_lng) * (max_lat - min_lat)

    def _should_use_aggregation(self, bbox_area: float) -> bool:
        """
        Determine if we should aggregate data based on bbox size.
        
        Thresholds:
        - < 0.001 sq degrees (~0.03° x 0.03°): Full detail, all segments
        - 0.001-0.01 sq degrees: Sample segments (every Nth)
        - > 0.01 sq degrees: Heavy aggregation
        """
        return bbox_area > 0.001

    def _calculate_bbox_area(
        self, min_lng: float, min_lat: float, max_lng: float, max_lat: float
    ) -> float:
        """Calculate approximate area of bounding box in square degrees."""
        return (max_lng - min_lng) * (max_lat - min_lat)

    def _sample_segments_intelligently(
        self,
        segments_df: pd.DataFrame,
        node_data: dict[str, Any],
        sample_rate: float,
    ) -> pd.DataFrame:
        """
        Intelligently sample segments, keeping high-variance/interesting ones.
        
        Strategy: Keep segments with:
        1. High or low walk scores (extremes are interesting)
        2. High score variance between endpoints (transitions)
        3. Random sampling of the rest
        """
        # Calculate score variance for each segment
        segments_df = segments_df.copy()
        segments_df["start_score"] = segments_df["id_start"].map(
            lambda x: node_data.get(x, {}).get("score", 0)
        )
        segments_df["end_score"] = segments_df["id_end"].map(
            lambda x: node_data.get(x, {}).get("score", 0)
        )
        segments_df["avg_score"] = (
            segments_df["start_score"] + segments_df["end_score"]
        ) / 2
        segments_df["score_variance"] = abs(
            segments_df["start_score"] - segments_df["end_score"]
        )

        # Calculate target count
        target_count = max(int(len(segments_df) * sample_rate), 100)

        # Priority sampling: keep interesting segments
        # 1. Top 20% by score variance (transitions are visually important)
        variance_threshold = segments_df["score_variance"].quantile(0.8)
        high_variance = segments_df[segments_df["score_variance"] >= variance_threshold]

        # 2. Extremes (very high or very low scores)
        high_score_threshold = segments_df["avg_score"].quantile(0.9)
        low_score_threshold = segments_df["avg_score"].quantile(0.1)
        extremes = segments_df[
            (segments_df["avg_score"] >= high_score_threshold)
            | (segments_df["avg_score"] <= low_score_threshold)
        ]

        # Combine priority segments
        priority = pd.concat([high_variance, extremes]).drop_duplicates()

        # Fill remaining with random sample
        remaining = segments_df[~segments_df.index.isin(priority.index)]
        remaining_count = max(target_count - len(priority), 0)

        if len(remaining) > remaining_count:
            random_sample = remaining.sample(n=remaining_count, random_state=42)
        else:
            random_sample = remaining

        # Combine and return
        result = pd.concat([priority, random_sample]).drop_duplicates()

        return result.drop(
            columns=["start_score", "end_score", "avg_score", "score_variance"]
        )

    def get_street_segments_in_bbox(
        self,
        min_lng: float,
        min_lat: float,
        max_lng: float,
        max_lat: float,
        use_full_geometry: bool = False,
        max_features: int | None = None,
    ) -> list[dict[str, Any]]:
        """
        Get street segments in a bounding box with walk scores.
        
        Automatically adapts detail level based on bbox size:
        - Small bbox (zoomed in): Full detail with all segments
        - Medium bbox: Sampled segments for performance
        - Large bbox (zoomed out): Aggregated/simplified data

        Args:
            min_lng: Minimum longitude
            min_lat: Minimum latitude
            max_lng: Maximum longitude
            max_lat: Maximum latitude
            use_full_geometry: If True, use pre-computed OSM geometries from S3.
                             If False, use simple 2-point lines (faster).
            max_features: Optional limit on number of features to return.

        Returns:
            List of GeoJSON features (LineStrings with properties)
        """
        # Calculate bbox area for smart sampling
        bbox_area = self._calculate_bbox_area(min_lng, min_lat, max_lng, max_lat)
        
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
        logger.info(
            f"Bbox area: {bbox_area:.6f} sq° "
            f"({(max_lng - min_lng):.4f}° x {(max_lat - min_lat):.4f}°)"
        )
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

        # Create lookup for node data (keep as integers to match segment IDs)
        node_data = df.set_index("id")[["lon", "lat", "score"]].to_dict("index")

        # Smart sampling based on bbox size
        if bbox_area > 0.001:  # ~0.03° x 0.03°
            if bbox_area > 0.01:
                # Very large area - aggressive sampling (keep ~10%)
                sample_rate = 0.1
                strategy = "heavy"
            else:
                # Medium area - moderate sampling (keep ~30%)
                sample_rate = 0.3
                strategy = "moderate"

            original_count = len(segments_df)
            segments_df = self._sample_segments_intelligently(
                segments_df, node_data, sample_rate
            )
            logger.info(
                f"Applied {strategy} sampling: {len(segments_df)}/{original_count} segments "
                f"({len(segments_df)/original_count*100:.1f}%)"
            )

        if use_full_geometry:
            # Load pre-computed geometries from S3 (FAST - no API calls!)
            geometries_df = self._load_street_geometries()
            features = self._get_segments_with_precomputed_geometry(
                segments_df, node_data, geometries_df
            )
        else:
            # Simple 2-point lines (even faster)
            features = self._get_simple_segments(segments_df, node_data)

        # Apply max_features limit if specified
        if max_features and len(features) > max_features:
            logger.warning(
                f"Limiting response from {len(features)} to {max_features} features"
            )
            features = features[:max_features]

        return features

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

    def _get_segments_with_precomputed_geometry(
        self,
        segments_df: pd.DataFrame,
        node_data: dict[str, Any],
        geometries_df: pd.DataFrame,
    ) -> list[dict[str, Any]]:
        """
        Use pre-computed OSM geometries from S3 for perfect alignment.

        This is MUCH faster than querying Overpass API in real-time!

        Args:
            segments_df: Street segments in bbox
            node_data: Walk score data for nodes
            geometries_df: Pre-computed geometries from S3

        Returns:
            GeoJSON features with full geometries
        """
        if geometries_df.empty:
            logger.warning(
                "No pre-computed geometries available, falling back to simple segments"
            )
            return self._get_simple_segments(segments_df, node_data)

        # OPTIMIZED: Use pandas merge instead of nested loops for 10x+ speedup
        # Merge segments with geometries on (id_start, id_end)
        merged = segments_df.merge(
            geometries_df[["id_start", "id_end", "geometry_json", "osm_way_id"]],
            on=["id_start", "id_end"],
            how="left",
        )

        logger.info(
            f"Merged {len(merged)} segments, {merged['geometry_json'].notna().sum()} with pre-computed geometry"
        )

        # Build features with full geometries
        features = []
        full_geom_count = 0

        for _, row in merged.iterrows():
            start_id = row["id_start"]
            end_id = row["id_end"]

            start_node = node_data.get(start_id)
            end_node = node_data.get(end_id)

            if not start_node or not end_node:
                continue

            avg_score = (start_node["score"] + end_node["score"]) / 2

            # Try to use pre-computed geometry
            geometry_json = row.get("geometry_json")
            
            if pd.notna(geometry_json):
                # Use pre-computed full OSM geometry
                try:
                    import json
                    coordinates = json.loads(geometry_json)
                    source = "precomputed_full_geometry"
                    full_geom_count += 1
                except Exception as e:
                    logger.warning(f"Failed to parse geometry for {start_id}->{end_id}: {e}")
                    # Fallback to simple line
                    coordinates = [
                        [float(start_node["lon"]), float(start_node["lat"])],
                        [float(end_node["lon"]), float(end_node["lat"])],
                    ]
                    source = "street_segments_fallback"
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

        logger.info(
            f"Returned {len(features)} segments ({full_geom_count} with pre-computed full geometry)"
        )
        return features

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
