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

export interface ContextInfo {
  street?: string;
  neighborhood?: string;
  postcode?: string;
  place?: string;
  region?: string;
  country?: string;
}

export interface SearchResult {
  name: string;
  mapbox_id: string;
  feature_type: "neighborhood" | "place" | "locality" | "poi" | "address" | "street" | string;
  address?: string;
  full_address?: string;
  place_formatted?: string;
  coordinates: Coordinates;
  bbox?: BoundingBox;  // Optional - only areas have bounding boxes
  context?: ContextInfo;
  poi_category?: string;
  poi_category_ids?: string[];
}
