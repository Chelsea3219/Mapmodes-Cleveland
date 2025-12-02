import React, { useState } from "react";
import mapboxgl from "mapbox-gl";
import "./NavigationPanel.css";
import { NavigationClient } from "../lib/navigationClient";
import type { NavigationRoute, RouteRequest } from "../types/navigation";
import LocationSearchInput from "./LocationSearchInput";

const navigationClient = new NavigationClient();

interface NavigationPanelProps {
  map: mapboxgl.Map | null;
  onClose?: () => void;
}

const NavigationPanel: React.FC<NavigationPanelProps> = ({ map, onClose }) => {
  const [mode, setMode] = useState<"simple" | "detailed">("simple");
  const [originInput, setOriginInput] = useState("");
  const [destInput, setDestInput] = useState("");
  const [originCoords, setOriginCoords] = useState<{ lat: number; lng: number } | null>(null);
  const [destCoords, setDestCoords] = useState<{ lat: number; lng: number } | null>(null);
  const [route, setRoute] = useState<NavigationRoute | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleOriginChange = (value: string, coords?: { lat: number; lng: number }) => {
    setOriginInput(value);
    if (coords) {
      setOriginCoords(coords);
    } else {
      setOriginCoords(null);
    }
  };

  const handleDestChange = (value: string, coords?: { lat: number; lng: number }) => {
    setDestInput(value);
    if (coords) {
      setDestCoords(coords);
    } else {
      setDestCoords(null);
    }
  };

  const parseCoordinates = (input: string): { lat: number; lng: number } | null => {
    // Try to parse "lat, lng" or "lat,lng"
    const match = input.trim().match(/^(-?\d+\.?\d*)\s*,\s*(-?\d+\.?\d*)$/);
    if (match) {
      const lat = parseFloat(match[1]);
      const lng = parseFloat(match[2]);
      if (Number.isFinite(lat) && Number.isFinite(lng)) {
        return { lat, lng };
      }
    }
    return null;
  };

  const handleUseCurrentLocation = async (type: "origin" | "dest") => {
    if (!navigator.geolocation) {
      setError("Geolocation is not supported by your browser");
      return;
    }

    navigator.geolocation.getCurrentPosition(
      (position) => {
        const coords = {
          lat: position.coords.latitude,
          lng: position.coords.longitude,
        };
        const coordString = `${coords.lat.toFixed(6)}, ${coords.lng.toFixed(6)}`;
        
        if (type === "origin") {
          setOriginInput(coordString);
          setOriginCoords(coords);
        } else {
          setDestInput(coordString);
          setDestCoords(coords);
        }
      },
      (error) => {
        setError(`Failed to get location: ${error.message}`);
      }
    );
  };

  const handleGetRoute = async () => {
    setError(null);
    
    // Use coords from search, or try to parse as coordinates
    const origin = originCoords || parseCoordinates(originInput);
    const dest = destCoords || parseCoordinates(destInput);

    if (!origin) {
      setError("Please search for a starting location or enter coordinates (e.g., 41.5051, -81.6934)");
      return;
    }

    if (!dest) {
      setError("Please search for a destination or enter coordinates (e.g., 41.5009, -81.6746)");
      return;
    }

    setLoading(true);

    try {
      const request: RouteRequest = {
        origin_lat: origin.lat,
        origin_lng: origin.lng,
        dest_lat: dest.lat,
        dest_lng: dest.lng,
      };

      const navigationRoute = await navigationClient.getDirections(request);
      setRoute(navigationRoute);
      
      // Render route on map
      if (map) {
        renderRouteOnMap(navigationRoute);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to get route");
      setRoute(null);
    } finally {
      setLoading(false);
    }
  };

  const renderRouteOnMap = (navigationRoute: NavigationRoute) => {
    if (!map || !map.isStyleLoaded()) return;

    // Remove existing route layers and sources
    if (map.getLayer("route-line")) map.removeLayer("route-line");
    if (map.getLayer("route-arrows")) map.removeLayer("route-arrows");
    if (map.getLayer("route-start")) map.removeLayer("route-start");
    if (map.getLayer("route-end")) map.removeLayer("route-end");
    if (map.getSource("route")) map.removeSource("route");
    if (map.getSource("route-points")) map.removeSource("route-points");

    // Handle both GeoJSON Feature and plain geometry
    // The API returns a Feature with nested geometry.geometry
    const geometry = (navigationRoute.geometry as any).geometry || navigationRoute.geometry;
    
    // Add route source
    const routeGeoJSON: GeoJSON.Feature<GeoJSON.LineString> = {
      type: "Feature",
      properties: {},
      geometry: geometry,
    };

    map.addSource("route", {
      type: "geojson",
      data: routeGeoJSON,
    });

    // Add route line layer
    map.addLayer({
      id: "route-line",
      type: "line",
      source: "route",
      layout: {
        "line-join": "round",
        "line-cap": "round",
      },
      paint: {
        "line-color": "#d946ef",
        "line-width": 5,
        "line-opacity": 0.9,
      },
    });

    // Add directional arrows on the route
    map.addLayer({
      id: "route-arrows",
      type: "symbol",
      source: "route",
      layout: {
        "symbol-placement": "line",
        "symbol-spacing": 50,
        "icon-image": "arrow",
        "icon-size": 0.5,
        "icon-rotation-alignment": "map",
        "icon-allow-overlap": true,
        "icon-ignore-placement": true,
      },
    });

    // Add start and end markers
    const coordinates = geometry.coordinates;
    const points: GeoJSON.FeatureCollection<GeoJSON.Point> = {
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          properties: { type: "start" },
          geometry: {
            type: "Point",
            coordinates: coordinates[0],
          },
        },
        {
          type: "Feature",
          properties: { type: "end" },
          geometry: {
            type: "Point",
            coordinates: coordinates[coordinates.length - 1],
          },
        },
      ],
    };

    map.addSource("route-points", {
      type: "geojson",
      data: points,
    });

    map.addLayer({
      id: "route-start",
      type: "circle",
      source: "route-points",
      filter: ["==", ["get", "type"], "start"],
      paint: {
        "circle-radius": 10,
        "circle-color": "#10b981",
        "circle-stroke-color": "#ffffff",
        "circle-stroke-width": 3,
      },
    });

    map.addLayer({
      id: "route-end",
      type: "circle",
      source: "route-points",
      filter: ["==", ["get", "type"], "end"],
      paint: {
        "circle-radius": 10,
        "circle-color": "#ef4444",
        "circle-stroke-color": "#ffffff",
        "circle-stroke-width": 3,
      },
    });

    // Fit map to route bounds
    const bounds = coordinates.reduce(
      (bounds: mapboxgl.LngLatBounds, coord: [number, number]) => bounds.extend(coord),
      new mapboxgl.LngLatBounds(coordinates[0] as [number, number], coordinates[0] as [number, number])
    );

    map.fitBounds(bounds, {
      padding: { top: 100, bottom: 100, left: 450, right: 100 },
      duration: 1000,
    });
  };

  const clearRoute = () => {
    setRoute(null);
    setError(null);
    setOriginInput("");
    setDestInput("");
    setOriginCoords(null);
    setDestCoords(null);
    
    // Remove route from map
    if (map && map.isStyleLoaded()) {
      if (map.getLayer("route-line")) map.removeLayer("route-line");
      if (map.getLayer("route-arrows")) map.removeLayer("route-arrows");
      if (map.getLayer("route-start")) map.removeLayer("route-start");
      if (map.getLayer("route-end")) map.removeLayer("route-end");
      if (map.getSource("route")) map.removeSource("route");
      if (map.getSource("route-points")) map.removeSource("route-points");
    }
  };

  return (
    <div className="navigation-panel">
      <div className="navigation-header">
        <h2>🚶 Walking Navigation</h2>
        {onClose && (
          <button className="close-button" onClick={onClose} aria-label="Close">
            ×
          </button>
        )}
        <div className="navigation-toggle">
          <button
            className={`toggle-button ${mode === "simple" ? "active" : ""}`}
            onClick={() => setMode("simple")}
          >
            Quick Route
          </button>
          <button
            className={`toggle-button ${mode === "detailed" ? "active" : ""}`}
            onClick={() => setMode("detailed")}
          >
            Turn-by-Turn
          </button>
        </div>
      </div>

      <div className="navigation-inputs">
        <LocationSearchInput
          id="origin"
          label="Starting Location"
          icon="📍"
          placeholder="Search for a location..."
          value={originInput}
          onChange={handleOriginChange}
          onUseCurrentLocation={() => handleUseCurrentLocation("origin")}
        />

        <LocationSearchInput
          id="destination"
          label="Destination"
          icon="🎯"
          placeholder="Search for a destination..."
          value={destInput}
          onChange={handleDestChange}
          onUseCurrentLocation={() => handleUseCurrentLocation("dest")}
        />

        {route && (
          <button
            className="get-route-button"
            onClick={clearRoute}
            style={{ background: "#ef4444" }}
          >
            Clear Route
          </button>
        )}
        {!route && (
          <button
            className="get-route-button"
            onClick={handleGetRoute}
            disabled={loading || !originInput || !destInput}
          >
            {loading ? "Finding Route..." : "Get Directions"}
          </button>
        )}
      </div>

      <div className="navigation-content">
        {loading && (
          <div className="loading-state">
            <div className="loading-spinner"></div>
            <p>Calculating route...</p>
          </div>
        )}

        {error && !loading && (
          <div className="error-state">
            <div className="error-icon">⚠️</div>
            <p>{error}</p>
          </div>
        )}

        {!route && !loading && !error && (
          <div className="empty-state">
            <div style={{ fontSize: "48px", marginBottom: "16px" }}>🗺️</div>
            <p>Search for locations to get walking directions</p>
            <p style={{ fontSize: "12px", marginTop: "8px", color: "#9ca3af" }}>
              Try "Little Italy" or "Cleveland Museum of Art"
            </p>
          </div>
        )}

        {route && !loading && (
          <>
            <div className="route-summary">
              <div className="summary-stats">
                <div className="stat">
                  <span className="stat-value">
                    {NavigationClient.formatDistance(route.summary.total_distance_meters)}
                  </span>
                  <span className="stat-label">Distance</span>
                </div>
                <div className="stat">
                  <span className="stat-value">
                    {NavigationClient.formatDuration(route.summary.total_duration_seconds)}
                  </span>
                  <span className="stat-label">Duration</span>
                </div>
                {route.walk_score_avg !== null && (
                  <div className="stat">
                    <span className="stat-value">{route.walk_score_avg.toFixed(0)}</span>
                    <span className="stat-label">Walk Score</span>
                  </div>
                )}
              </div>

              {(route.summary.start_address || route.summary.end_address) && (
                <div className="summary-addresses">
                  {route.summary.start_address && (
                    <div className="address-row">
                      <span className="address-icon">🟢</span>
                      <span>{route.summary.start_address}</span>
                    </div>
                  )}
                  {route.summary.end_address && (
                    <div className="address-row">
                      <span className="address-icon">🔴</span>
                      <span>{route.summary.end_address}</span>
                    </div>
                  )}
                </div>
              )}
            </div>

            {mode === "detailed" && route.steps && route.steps.length > 0 && (
              <div className="route-steps">
                <h3>Turn-by-Turn Directions</h3>
                {route.steps.map((step, index) => (
                  <div key={index} className="step">
                    <div className="step-number">{index + 1}</div>
                    <div className="step-content">
                      <div className="step-instruction">{step.instruction}</div>
                      <div className="step-details">
                        {NavigationClient.formatDistance(step.distance_meters)} •{" "}
                        {step.street_name}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
};

export default NavigationPanel;
