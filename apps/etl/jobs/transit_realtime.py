"""
Transit Real-Time Data Ingestion Job

This module fetches and processes GTFS-Realtime data from Cleveland RTA (GCRTA).
GTFS-RT provides real-time transit information including:
- Vehicle Positions: Current location of buses and trains
- Trip Updates: Arrival/departure predictions and delays
- Service Alerts: Disruptions, detours, and announcements

Data Sources (GCRTA):
- Static GTFS: https://transitfeeds.com/p/greater-cleveland-regional-transit-authority/214
- Vehicle Positions: GTFS-RT feed
- Trip Updates: GTFS-RT feed  
- Service Alerts: GTFS-RT feed

Alternative: Use the Transit App API or Google Transit APIs
"""

import os
import json
import logging
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional
import requests
import boto3
from google.transit import gtfs_realtime_pb2

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# GCRTA GTFS-Realtime feed URLs
# Note: These URLs need to be verified with GCRTA - they may require API keys
GTFS_RT_FEEDS = {
    "vehicle_positions": os.environ.get(
        "GCRTA_VEHICLE_POSITIONS_URL",
        "http://api.riderta.com/vehicle-positions"  # Placeholder - verify with GCRTA
    ),
    "trip_updates": os.environ.get(
        "GCRTA_TRIP_UPDATES_URL", 
        "http://api.riderta.com/trip-updates"  # Placeholder - verify with GCRTA
    ),
    "service_alerts": os.environ.get(
        "GCRTA_SERVICE_ALERTS_URL",
        "http://api.riderta.com/service-alerts"  # Placeholder - verify with GCRTA
    ),
}

# S3 configuration
S3_BUCKET = os.environ.get("S3_CURATED_BUCKET", "mapsmodes-dev-curated-data")
s3_client = boto3.client("s3")


def fetch_gtfs_realtime(feed_url: str, feed_type: str) -> Optional[Any]:
    """
    Fetch and parse a GTFS-Realtime protobuf feed.
    
    Args:
        feed_url: URL of the GTFS-RT feed
        feed_type: Type of feed (vehicle_positions, trip_updates, service_alerts)
    
    Returns:
        Parsed GTFS-RT FeedMessage or None if failed
    """
    try:
        logger.info(f"Fetching {feed_type} from {feed_url}")
        
        response = requests.get(feed_url, timeout=30)
        response.raise_for_status()
        
        feed = gtfs_realtime_pb2.FeedMessage()
        feed.ParseFromString(response.content)
        
        logger.info(f"Successfully parsed {feed_type}: {len(feed.entity)} entities")
        return feed
        
    except requests.exceptions.RequestException as e:
        logger.error(f"Failed to fetch {feed_type}: {e}")
        return None
    except Exception as e:
        logger.error(f"Failed to parse {feed_type}: {e}")
        return None


def parse_vehicle_positions(feed: Any) -> List[Dict[str, Any]]:
    """
    Parse vehicle positions from GTFS-RT feed into GeoJSON-compatible format.
    
    Returns list of vehicle position records with:
    - vehicle_id, route_id, trip_id
    - latitude, longitude, bearing, speed
    - timestamp, occupancy_status
    """
    vehicles = []
    
    for entity in feed.entity:
        if not entity.HasField("vehicle"):
            continue
            
        vehicle = entity.vehicle
        position = vehicle.position if vehicle.HasField("position") else None
        
        if not position:
            continue
            
        record = {
            "vehicle_id": vehicle.vehicle.id if vehicle.HasField("vehicle") else entity.id,
            "route_id": vehicle.trip.route_id if vehicle.HasField("trip") else None,
            "trip_id": vehicle.trip.trip_id if vehicle.HasField("trip") else None,
            "latitude": position.latitude,
            "longitude": position.longitude,
            "bearing": position.bearing if position.HasField("bearing") else None,
            "speed": position.speed if position.HasField("speed") else None,
            "timestamp": datetime.fromtimestamp(
                vehicle.timestamp, tz=timezone.utc
            ).isoformat() if vehicle.timestamp else datetime.now(timezone.utc).isoformat(),
            "occupancy_status": gtfs_realtime_pb2.VehiclePosition.OccupancyStatus.Name(
                vehicle.occupancy_status
            ) if vehicle.HasField("occupancy_status") else None,
            "current_stop_sequence": vehicle.current_stop_sequence if vehicle.HasField("current_stop_sequence") else None,
            "stop_id": vehicle.stop_id if vehicle.HasField("stop_id") else None,
        }
        vehicles.append(record)
    
    return vehicles


def parse_trip_updates(feed: Any) -> List[Dict[str, Any]]:
    """
    Parse trip updates (arrival predictions) from GTFS-RT feed.
    
    Returns list of trip update records with delay information.
    """
    updates = []
    
    for entity in feed.entity:
        if not entity.HasField("trip_update"):
            continue
            
        trip_update = entity.trip_update
        trip = trip_update.trip
        
        for stop_time_update in trip_update.stop_time_update:
            record = {
                "trip_id": trip.trip_id,
                "route_id": trip.route_id if trip.HasField("route_id") else None,
                "stop_id": stop_time_update.stop_id,
                "stop_sequence": stop_time_update.stop_sequence if stop_time_update.HasField("stop_sequence") else None,
                "arrival_delay": stop_time_update.arrival.delay if stop_time_update.HasField("arrival") and stop_time_update.arrival.HasField("delay") else None,
                "arrival_time": datetime.fromtimestamp(
                    stop_time_update.arrival.time, tz=timezone.utc
                ).isoformat() if stop_time_update.HasField("arrival") and stop_time_update.arrival.HasField("time") else None,
                "departure_delay": stop_time_update.departure.delay if stop_time_update.HasField("departure") and stop_time_update.departure.HasField("delay") else None,
                "departure_time": datetime.fromtimestamp(
                    stop_time_update.departure.time, tz=timezone.utc
                ).isoformat() if stop_time_update.HasField("departure") and stop_time_update.departure.HasField("time") else None,
                "schedule_relationship": gtfs_realtime_pb2.TripUpdate.StopTimeUpdate.ScheduleRelationship.Name(
                    stop_time_update.schedule_relationship
                ) if stop_time_update.HasField("schedule_relationship") else "SCHEDULED",
            }
            updates.append(record)
    
    return updates


def parse_service_alerts(feed: Any) -> List[Dict[str, Any]]:
    """
    Parse service alerts from GTFS-RT feed.
    
    Returns list of alert records with affected routes/stops.
    """
    alerts = []
    
    for entity in feed.entity:
        if not entity.HasField("alert"):
            continue
            
        alert = entity.alert
        
        # Get affected entities
        affected_routes = []
        affected_stops = []
        for informed_entity in alert.informed_entity:
            if informed_entity.HasField("route_id"):
                affected_routes.append(informed_entity.route_id)
            if informed_entity.HasField("stop_id"):
                affected_stops.append(informed_entity.stop_id)
        
        # Get text content
        header_text = ""
        description_text = ""
        if alert.HasField("header_text"):
            for translation in alert.header_text.translation:
                if translation.language == "en" or not translation.language:
                    header_text = translation.text
                    break
        if alert.HasField("description_text"):
            for translation in alert.description_text.translation:
                if translation.language == "en" or not translation.language:
                    description_text = translation.text
                    break
        
        record = {
            "alert_id": entity.id,
            "header": header_text,
            "description": description_text,
            "cause": gtfs_realtime_pb2.Alert.Cause.Name(alert.cause) if alert.HasField("cause") else None,
            "effect": gtfs_realtime_pb2.Alert.Effect.Name(alert.effect) if alert.HasField("effect") else None,
            "affected_routes": affected_routes,
            "affected_stops": affected_stops,
            "active_period_start": datetime.fromtimestamp(
                alert.active_period[0].start, tz=timezone.utc
            ).isoformat() if alert.active_period and alert.active_period[0].HasField("start") else None,
            "active_period_end": datetime.fromtimestamp(
                alert.active_period[0].end, tz=timezone.utc
            ).isoformat() if alert.active_period and alert.active_period[0].HasField("end") else None,
        }
        alerts.append(record)
    
    return alerts


def create_vehicles_geojson(vehicles: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Convert vehicle positions to GeoJSON FeatureCollection.
    """
    features = []
    for vehicle in vehicles:
        if vehicle["latitude"] and vehicle["longitude"]:
            feature = {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [vehicle["longitude"], vehicle["latitude"]]
                },
                "properties": {
                    "vehicle_id": vehicle["vehicle_id"],
                    "route_id": vehicle["route_id"],
                    "trip_id": vehicle["trip_id"],
                    "bearing": vehicle["bearing"],
                    "speed": vehicle["speed"],
                    "timestamp": vehicle["timestamp"],
                    "occupancy_status": vehicle["occupancy_status"],
                }
            }
            features.append(feature)
    
    return {
        "type": "FeatureCollection",
        "metadata": {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "vehicle_count": len(features),
            "source": "GCRTA GTFS-Realtime"
        },
        "features": features
    }


def save_to_s3(data: Dict[str, Any], key: str) -> bool:
    """
    Save data to S3 bucket.
    """
    try:
        s3_client.put_object(
            Bucket=S3_BUCKET,
            Key=key,
            Body=json.dumps(data, indent=2),
            ContentType="application/json"
        )
        logger.info(f"Saved data to s3://{S3_BUCKET}/{key}")
        return True
    except Exception as e:
        logger.error(f"Failed to save to S3: {e}")
        return False


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Lambda handler for transit real-time data ingestion.
    
    This function:
    1. Fetches GTFS-RT feeds from GCRTA
    2. Parses vehicle positions, trip updates, and service alerts
    3. Converts to GeoJSON format
    4. Saves to S3 for API consumption
    
    Recommended: Run every 30-60 seconds for real-time updates
    """
    logger.info("Starting transit real-time data ingestion")
    
    results = {
        "vehicle_positions": {"success": False, "count": 0},
        "trip_updates": {"success": False, "count": 0},
        "service_alerts": {"success": False, "count": 0},
    }
    
    timestamp = datetime.now(timezone.utc)
    date_prefix = timestamp.strftime("%Y/%m/%d")
    time_suffix = timestamp.strftime("%H%M%S")
    
    # 1. Fetch and process vehicle positions
    vehicle_feed = fetch_gtfs_realtime(
        GTFS_RT_FEEDS["vehicle_positions"], 
        "vehicle_positions"
    )
    if vehicle_feed:
        vehicles = parse_vehicle_positions(vehicle_feed)
        geojson = create_vehicles_geojson(vehicles)
        
        # Save current snapshot (for API)
        save_to_s3(geojson, "transit/realtime/vehicles_current.json")
        
        # Save historical record
        save_to_s3(geojson, f"transit/realtime/history/{date_prefix}/vehicles_{time_suffix}.json")
        
        results["vehicle_positions"] = {"success": True, "count": len(vehicles)}
    
    # 2. Fetch and process trip updates
    trip_feed = fetch_gtfs_realtime(
        GTFS_RT_FEEDS["trip_updates"],
        "trip_updates"
    )
    if trip_feed:
        updates = parse_trip_updates(trip_feed)
        
        trip_data = {
            "generated_at": timestamp.isoformat(),
            "updates": updates
        }
        save_to_s3(trip_data, "transit/realtime/trip_updates_current.json")
        
        results["trip_updates"] = {"success": True, "count": len(updates)}
    
    # 3. Fetch and process service alerts
    alert_feed = fetch_gtfs_realtime(
        GTFS_RT_FEEDS["service_alerts"],
        "service_alerts"
    )
    if alert_feed:
        alerts = parse_service_alerts(alert_feed)
        
        alert_data = {
            "generated_at": timestamp.isoformat(),
            "alerts": alerts
        }
        save_to_s3(alert_data, "transit/realtime/alerts_current.json")
        
        results["service_alerts"] = {"success": True, "count": len(alerts)}
    
    return {
        "statusCode": 200,
        "body": json.dumps({
            "message": "Transit real-time ingestion complete",
            "timestamp": timestamp.isoformat(),
            "results": results
        })
    }


# Alternative: Using Transit App API (if GCRTA doesn't provide direct feeds)
def fetch_from_transit_app(lat: float, lng: float, radius_m: int = 1000) -> Dict[str, Any]:
    """
    Alternative: Fetch nearby transit data from Transit App API.
    Requires API key from https://transitapp.com/apis
    
    This is useful if GCRTA doesn't provide public GTFS-RT feeds.
    """
    api_key = os.environ.get("TRANSIT_APP_API_KEY")
    if not api_key:
        logger.warning("TRANSIT_APP_API_KEY not configured")
        return {}
    
    url = f"https://external.transitapp.com/v3/public/nearby_stops"
    params = {
        "lat": lat,
        "lon": lng,
        "max_distance": radius_m,
    }
    headers = {
        "apiKey": api_key
    }
    
    try:
        response = requests.get(url, params=params, headers=headers, timeout=30)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        logger.error(f"Transit App API error: {e}")
        return {}


if __name__ == "__main__":
    # For local testing
    result = lambda_handler({}, None)
    print(json.dumps(result, indent=2))
