export interface Location {
  latitude: number;
  longitude: number;
}

export interface RouteStep {
  instruction: string;
  distance_meters: number;
  duration_seconds: number;
  start_location: Location;
  end_location: Location;
  street_name: string;
  maneuver: string;
}

export interface RouteSummary {
  total_distance_meters: number;
  total_duration_seconds: number;
  num_steps: number;
  start_address: string | null;
  end_address: string | null;
}

export interface RouteGeometry {
  type: "LineString";
  coordinates: [number, number][]; // [lng, lat]
}

export interface NavigationRoute {
  steps: RouteStep[];
  geometry: RouteGeometry;
  summary: RouteSummary;
  walk_score_avg: number | null;
}

export interface RouteRequest {
  origin_lat: number;
  origin_lng: number;
  dest_lat: number;
  dest_lng: number;
}
