import React, { useEffect, useMemo, useRef, useState } from "react";
import mapboxgl from "mapbox-gl";
import "./NavigationPanel.css";
import { NavigationClient } from "../lib/navigationClient";
import type { NavigationRoute, RouteRequest } from "../types/navigation";
import type { SearchResult } from "../types/search";
import { fetchSearchResults } from "../lib/searchClient";
import { debounce } from "../lib/debounce";

const navigationClient = new NavigationClient();

interface NavigationPanelProps {
  map: mapboxgl.Map | null;
  onClose?: () => void;
}

const NavigationPanel: React.FC<NavigationPanelProps> = ({ map, onClose }) => {
  const [mode, setMode] = useState<"simple" | "detailed">("simple");
  const [originInput, setOriginInput] = useState("");
  const [destInput, setDestInput] = useState("");
  const [originSelected, setOriginSelected] = useState<{
    label: string;
    lat: number;
    lng: number;
  } | null>(null);
  const [destSelected, setDestSelected] = useState<{
    label: string;
    lat: number;
    lng: number;
  } | null>(null);
  const [originResults, setOriginResults] = useState<SearchResult[]>([]);
  const [destResults, setDestResults] = useState<SearchResult[]>([]);
  const [originLoading, setOriginLoading] = useState(false);
  const [destLoading, setDestLoading] = useState(false);
  const [originError, setOriginError] = useState<string | null>(null);
  const [destError, setDestError] = useState<string | null>(null);
  const [activeDropdown, setActiveDropdown] = useState<"origin" | "dest" | null>(null);
  const [route, setRoute] = useState<NavigationRoute | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const searchControllersRef = useRef<{
    origin: AbortController | null;
    dest: AbortController | null;
  }>({ origin: null, dest: null });

  useEffect(() => {
    return () => {
      searchControllersRef.current.origin?.abort();
      searchControllersRef.current.dest?.abort();
    };
  }, []);

  const resetSearchState = (type: "origin" | "dest") => {
    if (type === "origin") {
      setOriginResults([]);
      setOriginLoading(false);
      setOriginError(null);
    } else {
      setDestResults([]);
      setDestLoading(false);
      setDestError(null);
    }
    setActiveDropdown(null);
  };

  const runSearch = useMemo(
    () =>
      debounce(async (type: "origin" | "dest", value: string) => {
        const trimmed = value.trim();
        if (trimmed.length < 2) {
          resetSearchState(type);
          return;
        }

        const controller = new AbortController();
        if (searchControllersRef.current[type]) {
          searchControllersRef.current[type]?.abort();
        }
        searchControllersRef.current[type] = controller;

        if (type === "origin") {
          setOriginLoading(true);
          setOriginError(null);
        } else {
          setDestLoading(true);
          setDestError(null);
        }

        try {
          const data = await fetchSearchResults(trimmed, {
            signal: controller.signal,
            limit: 5,
          });

          if (type === "origin") {
            setOriginResults(data.results);
            setOriginLoading(false);
            setOriginError(null);
          } else {
            setDestResults(data.results);
            setDestLoading(false);
            setDestError(null);
          }
          setActiveDropdown(type);
        } catch (err) {
          if ((err as Error).name === "AbortError") {
            return;
          }
          const message = "Unable to search locations right now.";
          if (type === "origin") {
            setOriginError(message);
            setOriginLoading(false);
            setOriginResults([]);
          } else {
            setDestError(message);
            setDestLoading(false);
            setDestResults([]);
          }
          setActiveDropdown(type);
        }
      }, 250),
    [],
  );

  useEffect(() => {
    return () => {
      runSearch.cancel();
    };
  }, [runSearch]);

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
          setOriginSelected({
            label: "Current Location",
            lat: coords.lat,
            lng: coords.lng,
          });
          setActiveDropdown(null);
        } else {
          setDestInput(coordString);
          setDestSelected({
            label: "Current Location",
            lat: coords.lat,
            lng: coords.lng,
          });
          setActiveDropdown(null);
        }
      },
      (geoError) => {
        setError(`Failed to get location: ${geoError.message}`);
      },
    );
  };

  const handleSelectResult = (type: "origin" | "dest", result: SearchResult) => {
    const coords = {
      lat: result.coordinates.latitude,
      lng: result.coordinates.longitude,
    };
    const label = result.full_address || result.place_formatted || result.name;

    if (type === "origin") {
      setOriginInput(label);
      setOriginSelected({ label, ...coords });
      setOriginResults([]);
    } else {
      setDestInput(label);
      setDestSelected({ label, ...coords });
      setDestResults([]);
    }
    setActiveDropdown(null);
  };

  const handleGetRoute = async () => {
    setError(null);

    const origin = originSelected || parseCoordinates(originInput);
    const dest = destSelected || parseCoordinates(destInput);

    if (!origin) {
      setError("Please choose a start location from search results.");
      return;
    }

    if (!dest) {
      setError("Please choose a destination from search results.");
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
      (b: mapboxgl.LngLatBounds, coord: [number, number]) => b.extend(coord),
      new mapboxgl.LngLatBounds(coordinates[0] as [number, number], coordinates[0] as [number, number]),
    );

    map.fitBounds(bounds, {
      padding: { top: 100, bottom: 100, left: 450, right: 100 },
      duration: 1000,
    });
  };

  const clearRoute = () => {
    setRoute(null);
    setError(null);
    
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

  const renderSuggestions = (
    type: "origin" | "dest",
    results: SearchResult[],
    isLoading: boolean,
    searchError: string | null,
  ) => {
    const isActive = activeDropdown === type;
    if (!isActive) return null;

    return (
      <div className="nav-suggestions">
        {isLoading && <div className="nav-suggestion muted">Searching...</div>}
        {!isLoading && searchError && (
          <div className="nav-suggestion error">{searchError}</div>
        )}
        {!isLoading &&
          !searchError &&
          results.map((result, idx) => (
            <button
              key={`${result.mapbox_id || result.name}-${idx}`}
              type="button"
              className="nav-suggestion"
              onMouseDown={(event) => event.preventDefault()}
              onClick={() => handleSelectResult(type, result)}
            >
              <div className="nav-suggestion-name">{result.name}</div>
              <div className="nav-suggestion-meta">
                {result.place_formatted || result.full_address || "Cleveland, OH"}
              </div>
            </button>
          ))}
        {!isLoading && !searchError && results.length === 0 && (
          <div className="nav-suggestion muted">No matches found.</div>
        )}
      </div>
    );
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
        <div className="input-group">
          <label htmlFor="origin">Starting Point</label>
          <span className="input-icon">📍</span>
          <input
            id="origin"
            type="text"
            placeholder="Search for a start location"
            value={originInput}
            onChange={(e) => {
              const value = e.target.value;
              setOriginInput(value);
              setOriginSelected(null);
              runSearch("origin", value);
            }}
            onFocus={() => {
              if (originResults.length > 0) setActiveDropdown("origin");
            }}
            onBlur={() => setTimeout(() => setActiveDropdown(null), 150)}
          />
          <button
            className="use-current-location"
            onClick={() => handleUseCurrentLocation("origin")}
          >
            📍 Use my location
          </button>
          {renderSuggestions("origin", originResults, originLoading, originError)}
        </div>

        <div className="input-group">
          <label htmlFor="destination">Destination</label>
          <span className="input-icon">🎯</span>
          <input
            id="destination"
            type="text"
            placeholder="Search for a destination"
            value={destInput}
            onChange={(e) => {
              const value = e.target.value;
              setDestInput(value);
              setDestSelected(null);
              runSearch("dest", value);
            }}
            onFocus={() => {
              if (destResults.length > 0) setActiveDropdown("dest");
            }}
            onBlur={() => setTimeout(() => setActiveDropdown(null), 150)}
          />
          <button
            className="use-current-location"
            onClick={() => handleUseCurrentLocation("dest")}
          >
            📍 Use my location
          </button>
          {renderSuggestions("dest", destResults, destLoading, destError)}
        </div>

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
            disabled={
              loading ||
              (!originSelected && !parseCoordinates(originInput)) ||
              (!destSelected && !parseCoordinates(destInput))
            }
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
            <p>Enter coordinates to get walking directions</p>
            <p style={{ fontSize: "12px", marginTop: "8px", color: "#9ca3af" }}>
              Example: Little Italy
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

