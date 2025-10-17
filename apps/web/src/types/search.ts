export interface BoundingBox {
  min_lng: number;
  min_lat: number;
  max_lng: number;
  max_lat: number;
}

export interface Coordinates {
  latitude: number;
  longitude: number;
}

export interface SearchResult {
  name: string;
  feature_type: "neighborhood" | "place" | "locality" | string;
  place_formatted: string;
  coordinates: Coordinates;
  bbox: BoundingBox;
}
