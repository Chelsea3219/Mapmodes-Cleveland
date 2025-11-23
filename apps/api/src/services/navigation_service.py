"""
Navigation Service for calculating walking routes using pre-computed OSMnx graph.

This service loads a pre-computed walking network graph from S3 and uses it to:
- Calculate shortest walking paths between two points
- Generate turn-by-turn directions
- Estimate walking times and distances
- Integrate walk score data along routes
"""

import json
import logging
import pickle
from typing import Any

import boto3
import networkx as nx
import requests
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)


class NavigationService:
    """Service for calculating walking routes and directions."""

    def __init__(self, s3_bucket: str = "mapsmodes-dev-curated-data"):
        """Initialize the navigation service."""
        self.s3_bucket = s3_bucket
        self.s3_client = boto3.client("s3")
        self._walk_graph: nx.MultiDiGraph | None = None
        self._graph_metadata: dict[str, Any] | None = None
        
        # Average walking speed in meters per second (4.5 km/h ≈ 1.25 m/s)
        # This matches OSMnx default walking speed
        self.walking_speed_mps = 1.25

    def _load_walk_graph(self) -> nx.MultiDiGraph:
        """Load the pre-computed walking graph from S3."""
        if self._walk_graph is not None:
            return self._walk_graph

        try:
            # Load the pickled NetworkX graph from S3
            s3_key = "walk_network/cleveland_walk_graph.pkl"
            logger.info(f"Loading walk graph from s3://{self.s3_bucket}/{s3_key}")
            
            obj = self.s3_client.get_object(Bucket=self.s3_bucket, Key=s3_key)
            self._walk_graph = pickle.loads(obj["Body"].read())
            
            logger.info(
                f"Loaded walk graph with {self._walk_graph.number_of_nodes()} nodes "
                f"and {self._walk_graph.number_of_edges()} edges"
            )
            
            # Load metadata if available
            try:
                metadata_key = "walk_network/cleveland_walk_graph_metadata.json"
                metadata_obj = self.s3_client.get_object(Bucket=self.s3_bucket, Key=metadata_key)
                self._graph_metadata = json.loads(metadata_obj["Body"].read())
                logger.info(f"Loaded graph metadata: {self._graph_metadata}")
            except ClientError:
                logger.warning("Graph metadata not found, continuing without it")
                self._graph_metadata = {}
            
            return self._walk_graph
            
        except ClientError as e:
            logger.error(f"Failed to load walk graph from S3: {e}")
            raise ValueError(
                "Walk navigation data not available. Please run the walk graph ETL job first."
            )

    def _get_nearest_node(self, graph: nx.MultiDiGraph, lat: float, lng: float) -> int:
        """
        Find the nearest graph node to the given coordinates.
        
        Uses OSMnx's distance calculation to find the closest node.
        """
        try:
            # Import OSMnx for nearest node calculation
            import osmnx as ox
            
            # OSMnx uses (lat, lon) order, our API uses (lat, lng)
            nearest_node = ox.distance.nearest_nodes(graph, X=lng, Y=lat)
            return nearest_node
            
        except ImportError:
            # Fallback: manual calculation using Haversine
            logger.warning("OSMnx not available, using fallback nearest node calculation")
            return self._nearest_node_fallback(graph, lat, lng)

    def _nearest_node_fallback(self, graph: nx.MultiDiGraph, lat: float, lng: float) -> int:
        """Fallback method to find nearest node without OSMnx."""
        import math
        
        def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
            """Calculate Haversine distance in meters."""
            R = 6371000  # Earth radius in meters
            lat1_rad, lon1_rad = math.radians(lat1), math.radians(lon1)
            lat2_rad, lon2_rad = math.radians(lat2), math.radians(lon2)
            
            dlat = lat2_rad - lat1_rad
            dlon = lon2_rad - lon1_rad
            
            a = math.sin(dlat / 2) ** 2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon / 2) ** 2
            c = 2 * math.asin(math.sqrt(a))
            return R * c
        
        min_distance = float('inf')
        nearest_node = None
        
        for node, data in graph.nodes(data=True):
            node_lat = data.get('y')
            node_lon = data.get('x')
            
            if node_lat is None or node_lon is None:
                continue
            
            distance = haversine(lat, lng, node_lat, node_lon)
            
            if distance < min_distance:
                min_distance = distance
                nearest_node = node
        
        if nearest_node is None:
            raise ValueError("Could not find nearest node in graph")
        
        return nearest_node

    def _reverse_geocode(self, lat: float, lng: float) -> str | None:
        """
        Get human-readable address from coordinates using Nominatim.
        
        Args:
            lat: Latitude
            lng: Longitude
            
        Returns:
            Address string or None if geocoding fails
        """
        try:
            # Use Nominatim (OpenStreetMap) reverse geocoding
            url = "https://nominatim.openstreetmap.org/reverse"
            params = {
                "lat": lat,
                "lon": lng,
                "format": "json",
                "zoom": 18,  # Street level detail
            }
            headers = {
                "User-Agent": "MapsModes/1.0 (Cleveland Walking App)"
            }
            
            response = requests.get(url, params=params, headers=headers, timeout=5)
            response.raise_for_status()
            
            data = response.json()
            
            # Extract address from response
            if "display_name" in data:
                return data["display_name"]
            elif "address" in data:
                # Build address from components
                addr = data["address"]
                parts = []
                if addr.get("house_number") and addr.get("road"):
                    parts.append(f"{addr['house_number']} {addr['road']}")
                elif addr.get("road"):
                    parts.append(addr["road"])
                if addr.get("city"):
                    parts.append(addr["city"])
                if addr.get("state"):
                    parts.append(addr["state"])
                return ", ".join(parts) if parts else None
            
            return None
            
        except Exception as e:
            logger.warning(f"Reverse geocoding failed for ({lat}, {lng}): {e}")
            return None

    def _generate_turn_instructions(
        self, 
        graph: nx.MultiDiGraph, 
        route_nodes: list[int]
    ) -> list[dict[str, Any]]:
        """
        Generate turn-by-turn instructions from route nodes.
        
        Args:
            graph: The walking network graph
            route_nodes: List of node IDs in the route
            
        Returns:
            List of step dictionaries with instructions and coordinates
        """
        steps = []
        
        for i in range(len(route_nodes) - 1):
            current_node = route_nodes[i]
            next_node = route_nodes[i + 1]
            
            # Get node coordinates
            current_data = graph.nodes[current_node]
            next_data = graph.nodes[next_node]
            
            current_lat = current_data.get('y', 0)
            current_lng = current_data.get('x', 0)
            next_lat = next_data.get('y', 0)
            next_lng = next_data.get('x', 0)
            
            # Get edge data for this segment
            edge_data = graph.get_edge_data(current_node, next_node)
            
            # Handle MultiDiGraph - get first edge if multiple exist
            if isinstance(edge_data, dict) and 0 in edge_data:
                edge_data = edge_data[0]
            
            # Extract street name and distance
            street_name = edge_data.get('name', 'Unknown Street')
            if isinstance(street_name, list):
                street_name = ', '.join(str(s) for s in street_name)
            
            distance_m = edge_data.get('length', 0)
            
            # Calculate travel time from distance and walking speed
            # Don't trust the graph's travel_time - it may be incorrect
            travel_time_s = distance_m / self.walking_speed_mps
            
            # Generate instruction
            if i == 0:
                instruction = f"Start on {street_name}"
                maneuver = "start"
            elif i == len(route_nodes) - 2:
                instruction = f"Arrive at destination on {street_name}"
                maneuver = "arrive"
            else:
                instruction = f"Continue on {street_name}"
                maneuver = "continue"
            
            steps.append({
                "instruction": instruction,
                "distance_meters": float(distance_m),
                "duration_seconds": float(travel_time_s),
                "start_location": {"lat": float(current_lat), "lng": float(current_lng)},
                "end_location": {"lat": float(next_lat), "lng": float(next_lng)},
                "street_name": str(street_name),
                "maneuver": maneuver,
            })
        
        return steps

    def _create_route_geometry(
        self, 
        graph: nx.MultiDiGraph, 
        route_nodes: list[int]
    ) -> dict[str, Any]:
        """
        Create GeoJSON LineString geometry from route nodes.
        
        Args:
            graph: The walking network graph
            route_nodes: List of node IDs in the route
            
        Returns:
            GeoJSON Feature with LineString geometry
        """
        coordinates = []
        
        for node_id in route_nodes:
            node_data = graph.nodes[node_id]
            lat = node_data.get('y', 0)
            lng = node_data.get('x', 0)
            coordinates.append([float(lng), float(lat)])  # GeoJSON uses [lng, lat]
        
        return {
            "type": "Feature",
            "geometry": {
                "type": "LineString",
                "coordinates": coordinates
            },
            "properties": {
                "route_type": "walking",
                "num_nodes": len(route_nodes)
            }
        }

    def calculate_route(
        self,
        origin_lat: float,
        origin_lng: float,
        dest_lat: float,
        dest_lng: float,
        include_walk_score: bool = True,
    ) -> dict[str, Any] | None:
        """
        Calculate a walking route between two points.
        
        Args:
            origin_lat: Starting point latitude
            origin_lng: Starting point longitude
            dest_lat: Destination latitude
            dest_lng: Destination longitude
            include_walk_score: Whether to include walk score analysis
            
        Returns:
            Route data dictionary with steps, geometry, and summary, or None if no route found
        """
        graph = self._load_walk_graph()
        
        # Find nearest nodes
        origin_node = self._get_nearest_node(graph, origin_lat, origin_lng)
        dest_node = self._get_nearest_node(graph, dest_lat, dest_lng)
        
        logger.info(f"Calculating route from node {origin_node} to node {dest_node}")
        
        # Calculate shortest path
        try:
            route_nodes = nx.shortest_path(
                graph, 
                origin_node, 
                dest_node, 
                weight='travel_time'
            )
        except nx.NetworkXNoPath:
            logger.warning(f"No path found from {origin_node} to {dest_node}")
            return None
        
        # Generate turn-by-turn instructions
        steps = self._generate_turn_instructions(graph, route_nodes)
        
        # Create route geometry
        geometry = self._create_route_geometry(graph, route_nodes)
        
        # Calculate totals
        total_distance = sum(step["distance_meters"] for step in steps)
        total_duration = sum(step["duration_seconds"] for step in steps)
        
        # Calculate average walk score if requested
        walk_score_avg = None
        if include_walk_score:
            try:
                from src.services.walk_score_service import WalkScoreService
                walk_score_service = WalkScoreService()
                
                # Sample points along route for walk score
                # Use every 10th node or at least 5 points
                sample_interval = max(1, len(route_nodes) // 10)
                sample_nodes = route_nodes[::sample_interval]
                
                scores = []
                for node_id in sample_nodes:
                    node_data = graph.nodes[node_id]
                    lat = node_data.get('y')
                    lng = node_data.get('x')
                    
                    if lat and lng:
                        result = walk_score_service.get_score_by_coordinates(
                            lat=lat, lng=lng, radius_meters=100
                        )
                        if result.get('score'):
                            scores.append(result['score'])
                
                if scores:
                    walk_score_avg = sum(scores) / len(scores)
                    logger.info(f"Average walk score along route: {walk_score_avg:.1f}")
                    
            except Exception as e:
                logger.warning(f"Could not calculate walk score: {e}")
        
        # Get start and end addresses via reverse geocoding
        start_address = self._reverse_geocode(origin_lat, origin_lng)
        end_address = self._reverse_geocode(dest_lat, dest_lng)
        
        return {
            "steps": steps,
            "geometry": geometry,
            "summary": {
                "total_distance_meters": total_distance,
                "total_duration_seconds": total_duration,
                "start_address": start_address,
                "end_address": end_address,
            },
            "walk_score_avg": walk_score_avg,
        }

    def calculate_route_summary(
        self,
        origin_lat: float,
        origin_lng: float,
        dest_lat: float,
        dest_lng: float,
    ) -> dict[str, Any] | None:
        """
        Calculate route summary without detailed turn-by-turn directions.
        
        Faster than full route calculation as it skips instruction generation.
        
        Args:
            origin_lat: Starting point latitude
            origin_lng: Starting point longitude
            dest_lat: Destination latitude
            dest_lng: Destination longitude
            
        Returns:
            Summary dictionary with distance and duration, or None if no route found
        """
        graph = self._load_walk_graph()
        
        # Find nearest nodes
        origin_node = self._get_nearest_node(graph, origin_lat, origin_lng)
        dest_node = self._get_nearest_node(graph, dest_lat, dest_lng)
        
        # Calculate shortest path using length (distance) as weight
        try:
            route_nodes = nx.shortest_path(
                graph, 
                origin_node, 
                dest_node, 
                weight='length'  # Use distance, not travel_time
            )
        except nx.NetworkXNoPath:
            logger.warning(f"No path found from {origin_node} to {dest_node}")
            return None
        
        # Calculate totals by summing edge lengths and computing travel time
        total_distance = 0
        
        for i in range(len(route_nodes) - 1):
            current_node = route_nodes[i]
            next_node = route_nodes[i + 1]
            
            edge_data = graph.get_edge_data(current_node, next_node)
            if isinstance(edge_data, dict) and 0 in edge_data:
                edge_data = edge_data[0]
            
            total_distance += edge_data.get('length', 0)
        
        # Calculate duration from distance with correct walking speed
        total_duration = total_distance / self.walking_speed_mps
        
        # Get start and end addresses via reverse geocoding
        start_address = self._reverse_geocode(origin_lat, origin_lng)
        end_address = self._reverse_geocode(dest_lat, dest_lng)
        
        return {
            "total_distance_meters": total_distance,
            "total_duration_seconds": total_duration,
            "num_steps": len(route_nodes) - 1,
            "start_address": start_address,
            "end_address": end_address,
        }
