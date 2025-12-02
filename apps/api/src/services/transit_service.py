"""
Transit Service

Provides access to real-time transit data including:
- Live vehicle positions
- Trip updates and delays
- Service alerts
- Transit score calculations
- Static GTFS data (stops, routes, shapes)
"""

import os
import json
import logging
import math
from typing import Dict, List, Any, Optional
from datetime import datetime, timezone
import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)

# S3 configuration
S3_BUCKET = os.environ.get("S3_CURATED_BUCKET", "mapsmodes-dev-curated-data")
s3_client = boto3.client("s3")


class TransitService:
    """Service for accessing real-time and static transit data."""
    
    def __init__(self):
        self.bucket = S3_BUCKET
        self._vehicles_cache: Optional[Dict] = None
        self._vehicles_cache_time: Optional[datetime] = None
        self._stops_cache: Optional[Dict] = None
        self._routes_cache: Optional[Dict] = None
        self._frequencies_cache: Optional[Dict] = None
        self._alerts_cache: Optional[Dict] = None
        self._cache_ttl_seconds = 30  # Cache for 30 seconds (realtime)
        self._static_cache_ttl_seconds = 3600  # Cache for 1 hour (static)
    
    def _load_from_s3(self, key: str) -> Optional[Dict]:
        """Load JSON data from S3."""
        try:
            response = s3_client.get_object(Bucket=self.bucket, Key=key)
            return json.loads(response["Body"].read().decode("utf-8"))
        except ClientError as e:
            if e.response["Error"]["Code"] == "NoSuchKey":
                logger.warning(f"S3 key not found: {key}")
            else:
                logger.error(f"S3 error loading {key}: {e}")
            return None
        except Exception as e:
            logger.error(f"Error loading {key}: {e}")
            return None
    
    def get_stops(
        self,
        min_lat: Optional[float] = None,
        max_lat: Optional[float] = None,
        min_lng: Optional[float] = None,
        max_lng: Optional[float] = None,
        limit: int = 100,
    ) -> Dict[str, Any]:
        """
        Get transit stops, optionally filtered by bounding box.
        
        Returns GeoJSON FeatureCollection of stops.
        """
        if not self._stops_cache:
            self._stops_cache = self._load_from_s3("transit/static/stops.json")
        
        if not self._stops_cache:
            return {
                "type": "FeatureCollection",
                "metadata": {
                    "error": "No stop data available",
                    "message": "Run gtfs_static_ingest job to load GTFS data"
                },
                "features": []
            }
        
        features = self._stops_cache.get("features", [])
        
        # Filter by bounding box
        if all(v is not None for v in [min_lat, max_lat, min_lng, max_lng]):
            features = [
                f for f in features
                if (
                    min_lng <= f["geometry"]["coordinates"][0] <= max_lng
                    and min_lat <= f["geometry"]["coordinates"][1] <= max_lat
                )
            ]
        
        # Limit results
        features = features[:limit]
        
        return {
            "type": "FeatureCollection",
            "metadata": {
                **self._stops_cache.get("metadata", {}),
                "filtered_count": len(features),
            },
            "features": features
        }
    
    def get_nearby_stops(
        self,
        lat: float,
        lng: float,
        radius_meters: float = 500,
        limit: int = 20,
    ) -> Dict[str, Any]:
        """
        Get transit stops within a radius of a location.
        
        Uses Haversine formula for distance calculation.
        """
        if not self._stops_cache:
            self._stops_cache = self._load_from_s3("transit/static/stops.json")
        
        if not self._stops_cache:
            return {
                "location": {"lat": lat, "lng": lng},
                "radius_meters": radius_meters,
                "stops": [],
                "message": "No stop data available"
            }
        
        nearby = []
        for feature in self._stops_cache.get("features", []):
            stop_lng = feature["geometry"]["coordinates"][0]
            stop_lat = feature["geometry"]["coordinates"][1]
            
            distance = self._haversine_distance(lat, lng, stop_lat, stop_lng)
            
            if distance <= radius_meters:
                nearby.append({
                    **feature["properties"],
                    "lat": stop_lat,
                    "lng": stop_lng,
                    "distance_meters": round(distance, 1),
                })
        
        # Sort by distance
        nearby.sort(key=lambda x: x["distance_meters"])
        
        return {
            "location": {"lat": lat, "lng": lng},
            "radius_meters": radius_meters,
            "stop_count": len(nearby[:limit]),
            "stops": nearby[:limit]
        }
    
    def _haversine_distance(self, lat1: float, lng1: float, lat2: float, lng2: float) -> float:
        """Calculate distance between two points in meters using Haversine formula."""
        R = 6371000  # Earth's radius in meters
        
        phi1 = math.radians(lat1)
        phi2 = math.radians(lat2)
        delta_phi = math.radians(lat2 - lat1)
        delta_lambda = math.radians(lng2 - lng1)
        
        a = math.sin(delta_phi/2)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda/2)**2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
        
        return R * c
    
    def get_routes(self, route_type: Optional[int] = None) -> Dict[str, Any]:
        """
        Get all transit routes.
        
        Args:
            route_type: Filter by GTFS route type (0=tram, 1=subway, 2=rail, 3=bus)
        """
        if not self._routes_cache:
            self._routes_cache = self._load_from_s3("transit/static/routes.json")
        
        if not self._routes_cache:
            return {
                "routes": [],
                "message": "No route data available"
            }
        
        routes = self._routes_cache.get("routes", [])
        
        if route_type is not None:
            routes = [r for r in routes if r.get("route_type") == route_type]
        
        return {
            "generated_at": self._routes_cache.get("generated_at"),
            "route_count": len(routes),
            "routes": routes
        }
    
    def get_route_frequencies(self) -> Dict[str, Any]:
        """Get service frequency data for routes."""
        if not self._frequencies_cache:
            self._frequencies_cache = self._load_from_s3("transit/static/frequencies.json")
        
        if not self._frequencies_cache:
            return {
                "frequencies": [],
                "message": "No frequency data available"
            }
        
        return self._frequencies_cache
    
    def get_vehicle_positions(
        self,
        min_lat: Optional[float] = None,
        max_lat: Optional[float] = None,
        min_lng: Optional[float] = None,
        max_lng: Optional[float] = None,
        route_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Get current vehicle positions, optionally filtered by bounding box or route.
        
        Returns GeoJSON FeatureCollection of vehicle positions.
        """
        # Check cache
        now = datetime.now(timezone.utc)
        if (
            self._vehicles_cache 
            and self._vehicles_cache_time 
            and (now - self._vehicles_cache_time).total_seconds() < self._cache_ttl_seconds
        ):
            data = self._vehicles_cache
        else:
            data = self._load_from_s3("transit/realtime/vehicles_current.json")
            if data:
                self._vehicles_cache = data
                self._vehicles_cache_time = now
        
        if not data:
            return {
                "type": "FeatureCollection",
                "metadata": {
                    "error": "No vehicle data available",
                    "message": "Transit real-time data not yet ingested. Run the transit_realtime ETL job first."
                },
                "features": []
            }
        
        features = data.get("features", [])
        
        # Filter by bounding box
        if all(v is not None for v in [min_lat, max_lat, min_lng, max_lng]):
            features = [
                f for f in features
                if (
                    min_lng <= f["geometry"]["coordinates"][0] <= max_lng
                    and min_lat <= f["geometry"]["coordinates"][1] <= max_lat
                )
            ]
        
        # Filter by route
        if route_id:
            features = [
                f for f in features
                if f["properties"].get("route_id") == route_id
            ]
        
        return {
            "type": "FeatureCollection",
            "metadata": {
                **data.get("metadata", {}),
                "filtered_count": len(features),
                "filters_applied": {
                    "bbox": [min_lng, min_lat, max_lng, max_lat] if all(v is not None for v in [min_lat, max_lat, min_lng, max_lng]) else None,
                    "route_id": route_id
                }
            },
            "features": features
        }
    
    def get_service_alerts(
        self,
        route_id: Optional[str] = None,
        active_only: bool = True,
    ) -> Dict[str, Any]:
        """
        Get current service alerts.
        
        Args:
            route_id: Filter to alerts affecting specific route
            active_only: Only return currently active alerts
        
        Returns alerts data.
        """
        data = self._load_from_s3("transit/realtime/alerts_current.json")
        
        if not data:
            return {
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "alerts": [],
                "message": "No alert data available"
            }
        
        alerts = data.get("alerts", [])
        
        # Filter by route
        if route_id:
            alerts = [
                a for a in alerts
                if route_id in a.get("affected_routes", [])
            ]
        
        # Filter to active only
        if active_only:
            now = datetime.now(timezone.utc).isoformat()
            alerts = [
                a for a in alerts
                if (
                    (not a.get("active_period_start") or a["active_period_start"] <= now)
                    and (not a.get("active_period_end") or a["active_period_end"] >= now)
                )
            ]
        
        return {
            "generated_at": data.get("generated_at"),
            "alert_count": len(alerts),
            "alerts": alerts
        }
    
    def get_trip_updates(
        self,
        route_id: Optional[str] = None,
        stop_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Get trip updates (arrival predictions).
        
        Args:
            route_id: Filter to specific route
            stop_id: Filter to specific stop
        
        Returns trip update data with delay information.
        """
        data = self._load_from_s3("transit/realtime/trip_updates_current.json")
        
        if not data:
            return {
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "updates": [],
                "message": "No trip update data available"
            }
        
        updates = data.get("updates", [])
        
        # Filter by route
        if route_id:
            updates = [u for u in updates if u.get("route_id") == route_id]
        
        # Filter by stop
        if stop_id:
            updates = [u for u in updates if u.get("stop_id") == stop_id]
        
        return {
            "generated_at": data.get("generated_at"),
            "update_count": len(updates),
            "updates": updates
        }
    
    def calculate_transit_score(
        self,
        lat: float,
        lng: float,
        radius_meters: float = 500,
    ) -> Dict[str, Any]:
        """
        Calculate a transit score for a location based on:
        - Nearby stops/stations
        - Service frequency (when available)
        - Route coverage
        
        Score ranges from 0-100.
        
        Scoring methodology:
        - Stop Proximity (40 points): More stops within walking distance = higher score
        - Route Coverage (30 points): More unique routes = higher score
        - Closest Stop (30 points): Closer nearest stop = higher score
        """
        # Load stops if not cached
        if not self._stops_cache:
            self._stops_cache = self._load_from_s3("transit/static/stops.json")
        
        if not self._stops_cache or not self._stops_cache.get("features"):
            return {
                "location": {"lat": lat, "lng": lng},
                "transit_score": 0.0,
                "confidence": 0.0,
                "message": "No transit stop data available. Run GTFS ingest first.",
                "factors": {
                    "stop_proximity": 0.0,
                    "route_coverage": 0.0,
                    "closest_stop": 0.0,
                },
                "nearby_stops": [],
                "nearby_routes": [],
            }
        
        # Find all stops within radius
        nearby_stops = []
        for feature in self._stops_cache.get("features", []):
            stop_lng = feature["geometry"]["coordinates"][0]
            stop_lat = feature["geometry"]["coordinates"][1]
            
            distance = self._haversine_distance(lat, lng, stop_lat, stop_lng)
            
            if distance <= radius_meters:
                nearby_stops.append({
                    "stop_id": feature["properties"].get("stop_id"),
                    "stop_name": feature["properties"].get("stop_name"),
                    "lat": stop_lat,
                    "lng": stop_lng,
                    "distance_meters": round(distance, 1),
                })
        
        # Sort by distance
        nearby_stops.sort(key=lambda x: x["distance_meters"])
        
        # Calculate factors
        # 1. Stop Proximity Score (0-40 points)
        # Based on number of stops within walking distance
        # 10+ stops = 40 points, scales linearly
        stop_count = len(nearby_stops)
        stop_proximity_score = min(40, stop_count * 4)
        
        # 2. Route Coverage Score (0-30 points)
        # Get unique routes serving nearby stops
        # Load routes to check coverage
        if not self._routes_cache:
            self._routes_cache = self._load_from_s3("transit/static/routes.json")
        
        route_count = len(self._routes_cache.get("routes", [])) if self._routes_cache else 0
        # Estimate route coverage based on stop density
        # More stops typically means more routes
        estimated_routes = min(stop_count // 2, 10)  # Rough estimate
        route_coverage_score = min(30, estimated_routes * 3)
        
        # 3. Closest Stop Score (0-30 points)
        # Within 100m = 30 points, scales down to 0 at 500m
        if nearby_stops:
            closest_distance = nearby_stops[0]["distance_meters"]
            if closest_distance <= 100:
                closest_stop_score = 30
            elif closest_distance <= 500:
                # Linear interpolation: 30 at 100m, 0 at 500m
                closest_stop_score = 30 * (1 - (closest_distance - 100) / 400)
            else:
                closest_stop_score = 0
        else:
            closest_stop_score = 0
        
        # Calculate total score
        transit_score = stop_proximity_score + route_coverage_score + closest_stop_score
        transit_score = round(min(100, max(0, transit_score)), 1)
        
        # Determine confidence based on data quality
        confidence = 0.8 if nearby_stops else 0.3
        
        # Get list of unique route names for nearby area
        nearby_route_names = []
        if self._routes_cache:
            # Just list first few routes as an approximation
            for route in self._routes_cache.get("routes", [])[:5]:
                nearby_route_names.append({
                    "route_id": route.get("route_id"),
                    "route_name": route.get("route_short_name") or route.get("route_long_name"),
                    "route_type": route.get("route_type_name"),
                })
        
        return {
            "location": {"lat": lat, "lng": lng},
            "transit_score": transit_score,
            "confidence": confidence,
            "radius_meters": radius_meters,
            "factors": {
                "stop_proximity": round(stop_proximity_score, 1),
                "route_coverage": round(route_coverage_score, 1),
                "closest_stop": round(closest_stop_score, 1),
            },
            "nearby_stop_count": len(nearby_stops),
            "nearby_stops": nearby_stops[:10],  # Return top 10 closest
            "nearby_routes": nearby_route_names,
        }


# Singleton instance
_transit_service: Optional[TransitService] = None


def get_transit_service() -> TransitService:
    """Get or create TransitService singleton."""
    global _transit_service
    if _transit_service is None:
        _transit_service = TransitService()
    return _transit_service
