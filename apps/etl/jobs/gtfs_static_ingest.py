"""
GTFS Static Data Ingestion Job

Downloads and processes static GTFS data from GCRTA (Greater Cleveland Regional Transit Authority).
This provides foundational transit data including:
- Stops: All bus/train stop locations
- Routes: Transit routes and their details
- Schedules: Service times and frequencies
- Shapes: Route geometries for map display

Data Source:
- GTFS Static: http://www.riderta.com/sites/default/files/gtfs/latest/google_transit.zip
- Contact: realtime@gcrta.org
- Documentation: https://www.riderta.com/developers

This job should run weekly to keep schedule data current.
"""

import os
import io
import json
import logging
import zipfile
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional
import csv
import requests
import boto3

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# GCRTA GTFS Static feed URL
GTFS_STATIC_URL = os.environ.get(
    "GCRTA_GTFS_STATIC_URL",
    "http://www.riderta.com/sites/default/files/gtfs/latest/google_transit.zip"
)

# S3 configuration
S3_BUCKET = os.environ.get("S3_CURATED_BUCKET", "mapsmodes-dev-curated-data")
s3_client = boto3.client("s3")


def download_gtfs_zip(url: str) -> Optional[bytes]:
    """
    Download the GTFS zip file from GCRTA.
    
    Args:
        url: URL to the GTFS zip file
    
    Returns:
        Raw bytes of the zip file or None if failed
    """
    try:
        logger.info(f"Downloading GTFS from {url}")
        response = requests.get(url, timeout=120)
        response.raise_for_status()
        logger.info(f"Downloaded {len(response.content)} bytes")
        return response.content
    except requests.exceptions.RequestException as e:
        logger.error(f"Failed to download GTFS: {e}")
        return None


def parse_csv_from_zip(zip_content: bytes, filename: str) -> List[Dict[str, str]]:
    """
    Extract and parse a CSV file from the GTFS zip.
    
    Args:
        zip_content: Raw bytes of the zip file
        filename: Name of the CSV file to extract (e.g., 'stops.txt')
    
    Returns:
        List of dictionaries representing CSV rows
    """
    try:
        with zipfile.ZipFile(io.BytesIO(zip_content)) as zf:
            with zf.open(filename) as f:
                # Decode and parse CSV
                content = f.read().decode('utf-8-sig')  # Handle BOM if present
                reader = csv.DictReader(io.StringIO(content))
                rows = list(reader)
                logger.info(f"Parsed {len(rows)} rows from {filename}")
                return rows
    except KeyError:
        logger.warning(f"File {filename} not found in GTFS zip")
        return []
    except Exception as e:
        logger.error(f"Error parsing {filename}: {e}")
        return []


def process_stops(stops_data: List[Dict]) -> Dict[str, Any]:
    """
    Process stops.txt into GeoJSON format.
    
    Returns GeoJSON FeatureCollection of all transit stops.
    """
    features = []
    
    for stop in stops_data:
        try:
            lat = float(stop.get('stop_lat', 0))
            lon = float(stop.get('stop_lon', 0))
            
            if lat == 0 or lon == 0:
                continue
            
            feature = {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [lon, lat]
                },
                "properties": {
                    "stop_id": stop.get('stop_id'),
                    "stop_code": stop.get('stop_code'),
                    "stop_name": stop.get('stop_name'),
                    "stop_desc": stop.get('stop_desc'),
                    "zone_id": stop.get('zone_id'),
                    "stop_url": stop.get('stop_url'),
                    "location_type": int(stop.get('location_type', 0)) if stop.get('location_type') else 0,
                    "parent_station": stop.get('parent_station'),
                    "wheelchair_boarding": int(stop.get('wheelchair_boarding', 0)) if stop.get('wheelchair_boarding') else 0,
                }
            }
            features.append(feature)
        except (ValueError, TypeError) as e:
            logger.warning(f"Skipping invalid stop: {e}")
            continue
    
    return {
        "type": "FeatureCollection",
        "metadata": {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "stop_count": len(features),
            "source": "GCRTA GTFS",
            "feed_url": GTFS_STATIC_URL,
        },
        "features": features
    }


def process_routes(routes_data: List[Dict]) -> Dict[str, Any]:
    """
    Process routes.txt into structured format.
    
    Returns route information with metadata.
    """
    routes = []
    
    # GTFS route types
    route_type_names = {
        0: "Tram/Light Rail",
        1: "Subway/Metro",
        2: "Rail",
        3: "Bus",
        4: "Ferry",
        5: "Cable Tram",
        6: "Aerial Lift",
        7: "Funicular",
        11: "Trolleybus",
        12: "Monorail",
    }
    
    for route in routes_data:
        try:
            route_type = int(route.get('route_type', 3))
            
            processed = {
                "route_id": route.get('route_id'),
                "agency_id": route.get('agency_id'),
                "route_short_name": route.get('route_short_name'),
                "route_long_name": route.get('route_long_name'),
                "route_desc": route.get('route_desc'),
                "route_type": route_type,
                "route_type_name": route_type_names.get(route_type, "Unknown"),
                "route_url": route.get('route_url'),
                "route_color": route.get('route_color') or "000000",
                "route_text_color": route.get('route_text_color') or "FFFFFF",
                "route_sort_order": int(route.get('route_sort_order', 0)) if route.get('route_sort_order') else 0,
            }
            routes.append(processed)
        except (ValueError, TypeError) as e:
            logger.warning(f"Skipping invalid route: {e}")
            continue
    
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "route_count": len(routes),
        "source": "GCRTA GTFS",
        "routes": routes
    }


def process_shapes(shapes_data: List[Dict]) -> Dict[str, Any]:
    """
    Process shapes.txt into GeoJSON LineStrings for route geometries.
    
    Returns GeoJSON FeatureCollection of route shapes.
    """
    # Group points by shape_id
    shapes: Dict[str, List] = {}
    
    for point in shapes_data:
        shape_id = point.get('shape_id')
        if not shape_id:
            continue
        
        if shape_id not in shapes:
            shapes[shape_id] = []
        
        try:
            shapes[shape_id].append({
                'lat': float(point.get('shape_pt_lat', 0)),
                'lon': float(point.get('shape_pt_lon', 0)),
                'sequence': int(point.get('shape_pt_sequence', 0)),
            })
        except (ValueError, TypeError):
            continue
    
    # Convert to GeoJSON LineStrings
    features = []
    for shape_id, points in shapes.items():
        # Sort by sequence
        points.sort(key=lambda x: x['sequence'])
        
        # Create coordinates array
        coordinates = [[p['lon'], p['lat']] for p in points if p['lat'] != 0 and p['lon'] != 0]
        
        if len(coordinates) < 2:
            continue
        
        feature = {
            "type": "Feature",
            "geometry": {
                "type": "LineString",
                "coordinates": coordinates
            },
            "properties": {
                "shape_id": shape_id,
                "point_count": len(coordinates),
            }
        }
        features.append(feature)
    
    return {
        "type": "FeatureCollection",
        "metadata": {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "shape_count": len(features),
            "source": "GCRTA GTFS",
        },
        "features": features
    }


def calculate_route_frequencies(
    stop_times_data: List[Dict],
    trips_data: List[Dict],
    calendar_data: List[Dict],
) -> Dict[str, Any]:
    """
    Calculate service frequency for each route.
    
    This helps determine transit score based on how often service runs.
    """
    # Build trip -> route mapping
    trip_to_route = {t['trip_id']: t['route_id'] for t in trips_data}
    
    # Build service_id -> days mapping
    service_days = {}
    for cal in calendar_data:
        service_id = cal.get('service_id')
        days = sum([
            int(cal.get('monday', 0)),
            int(cal.get('tuesday', 0)),
            int(cal.get('wednesday', 0)),
            int(cal.get('thursday', 0)),
            int(cal.get('friday', 0)),
            int(cal.get('saturday', 0)),
            int(cal.get('sunday', 0)),
        ])
        service_days[service_id] = days
    
    # Count trips per route
    route_trip_count: Dict[str, int] = {}
    for trip in trips_data:
        route_id = trip.get('route_id')
        service_id = trip.get('service_id')
        
        if route_id and service_id in service_days:
            if route_id not in route_trip_count:
                route_trip_count[route_id] = 0
            route_trip_count[route_id] += service_days.get(service_id, 1)
    
    # Calculate approximate frequency (trips per weekday)
    frequencies = {}
    for route_id, count in route_trip_count.items():
        # Rough estimate: divide by 5 weekdays
        daily_trips = count / 5 if count > 0 else 0
        
        # Estimate frequency in minutes (assuming 16-hour service day)
        if daily_trips > 0:
            frequency_minutes = (16 * 60) / daily_trips
        else:
            frequency_minutes = 999
        
        frequencies[route_id] = {
            "route_id": route_id,
            "weekly_trips": count,
            "estimated_daily_trips": round(daily_trips, 1),
            "estimated_frequency_minutes": round(frequency_minutes, 1),
            "frequency_category": categorize_frequency(frequency_minutes),
        }
    
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "route_count": len(frequencies),
        "frequencies": list(frequencies.values())
    }


def categorize_frequency(minutes: float) -> str:
    """Categorize frequency into human-readable buckets."""
    if minutes <= 10:
        return "frequent"  # Every 10 min or less
    elif minutes <= 20:
        return "moderate"  # Every 11-20 min
    elif minutes <= 30:
        return "regular"   # Every 21-30 min
    elif minutes <= 60:
        return "hourly"    # Every 31-60 min
    else:
        return "infrequent"  # More than hourly


def save_to_s3(data: Any, key: str, content_type: str = "application/json") -> bool:
    """Save data to S3 bucket."""
    try:
        if isinstance(data, (dict, list)):
            body = json.dumps(data, indent=2)
        else:
            body = data
        
        s3_client.put_object(
            Bucket=S3_BUCKET,
            Key=key,
            Body=body,
            ContentType=content_type
        )
        logger.info(f"Saved data to s3://{S3_BUCKET}/{key}")
        return True
    except Exception as e:
        logger.error(f"Failed to save to S3: {e}")
        return False


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Lambda handler for GTFS static data ingestion.
    
    This function:
    1. Downloads the GTFS zip from GCRTA
    2. Parses stops, routes, shapes, and schedules
    3. Converts to optimized formats (GeoJSON, JSON)
    4. Saves to S3 for API consumption
    
    Recommended: Run weekly to keep data current
    """
    logger.info("Starting GTFS static data ingestion")
    
    results = {
        "stops": {"success": False, "count": 0},
        "routes": {"success": False, "count": 0},
        "shapes": {"success": False, "count": 0},
        "frequencies": {"success": False, "count": 0},
    }
    
    # Download GTFS zip
    zip_content = download_gtfs_zip(GTFS_STATIC_URL)
    if not zip_content:
        return {
            "statusCode": 500,
            "body": json.dumps({
                "error": "Failed to download GTFS feed",
                "url": GTFS_STATIC_URL
            })
        }
    
    # Save raw zip for reference
    save_to_s3(zip_content, "transit/static/google_transit.zip", "application/zip")
    
    # Process stops
    stops_data = parse_csv_from_zip(zip_content, "stops.txt")
    if stops_data:
        stops_geojson = process_stops(stops_data)
        save_to_s3(stops_geojson, "transit/static/stops.json")
        results["stops"] = {"success": True, "count": len(stops_geojson["features"])}
    
    # Process routes
    routes_data = parse_csv_from_zip(zip_content, "routes.txt")
    if routes_data:
        routes_json = process_routes(routes_data)
        save_to_s3(routes_json, "transit/static/routes.json")
        results["routes"] = {"success": True, "count": len(routes_json["routes"])}
    
    # Process shapes (route geometries)
    shapes_data = parse_csv_from_zip(zip_content, "shapes.txt")
    if shapes_data:
        shapes_geojson = process_shapes(shapes_data)
        save_to_s3(shapes_geojson, "transit/static/shapes.json")
        results["shapes"] = {"success": True, "count": len(shapes_geojson["features"])}
    
    # Free memory before processing large files
    del zip_content
    
    # Process frequencies - skip for now due to memory constraints
    # The stop_times.txt file is very large (500k+ rows) and causes OOM
    # TODO: Implement streaming processing or use a larger memory Lambda
    logger.info("Skipping frequency calculation - stop_times.txt too large for current memory")
    results["frequencies"] = {"success": False, "reason": "skipped - memory optimization"}
    
    # Process trips for basic route info
    # trips_data = parse_csv_from_zip(zip_content, "trips.txt")
    # calendar_data = parse_csv_from_zip(zip_content, "calendar.txt")
    # if trips_data and calendar_data:
    #     frequencies = calculate_route_frequencies(stop_times_data, trips_data, calendar_data)
    #     save_to_s3(frequencies, "transit/static/frequencies.json")
    #     results["frequencies"] = {"success": True, "count": len(frequencies["frequencies"])}
    
    # Create summary metadata
    metadata = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_url": GTFS_STATIC_URL,
        "agency": "Greater Cleveland Regional Transit Authority (GCRTA)",
        "results": results,
    }
    save_to_s3(metadata, "transit/static/metadata.json")
    
    return {
        "statusCode": 200,
        "body": json.dumps({
            "message": "GTFS static data ingestion complete",
            "metadata": metadata
        })
    }


if __name__ == "__main__":
    # For local testing
    result = lambda_handler({}, None)
    print(json.dumps(result, indent=2))
