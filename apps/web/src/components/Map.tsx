import React, { useEffect, useRef, useState } from "react";
import mapboxgl from "mapbox-gl";
import "mapbox-gl/dist/mapbox-gl.css";
import "./Map.css";
import WalkScoreDisplay from "./WalkScoreDisplay";
import BikeScoreDisplay from "./BikeScoreDisplay";
import TransitScoreDisplay from "./TransitScoreDisplay";
import TransitStopsLayer from "./TransitStopsLayer";
import NavigationPanel from "./NavigationPanel";
import HeatmapToggle, { type HeatmapMode } from "./HeatmapToggle";
import type { SearchResult } from "../types/search";

interface MapProps {
  selectedLocation?: SearchResult | null;
  showNavigation?: boolean;
  onNavigationClose?: () => void;
  onLocationChange?: (location: string) => void;
}

mapboxgl.accessToken = import.meta.env.VITE_MAPBOX_TOKEN || "";

const Map: React.FC<MapProps> = ({
  selectedLocation,
  showNavigation = false,
  onNavigationClose,
  onLocationChange,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<mapboxgl.Map | null>(null);
  const initedRef = useRef(false);
  const lastLocationKeyRef = useRef<string | null>(null);
  const locationUpdateTimeoutRef = useRef<number | null>(null);

  const [rendered, setRendered] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [heatmapMode, setHeatmapMode] = useState<HeatmapMode>("walk");

  const [dbg, setDbg] = useState({
    styleLoads: 0,
    dataLoads: 0,
    dataLoading: 0,
  });

  useEffect(() => {
    console.log("Map useEffect called, initedRef.current:", initedRef.current);
    if (initedRef.current) return;
    initedRef.current = true;

    // Wait a bit for the DOM to be ready
    const initMap = () => {
      const container = document.querySelector(".map-container");
      console.log("Direct DOM query container:", container);

      if (!container) {
        console.error("Container not found via DOM query");
        setTimeout(initMap, 100); // Retry
        return;
      }

      // Remove any borders and ensure full width/height
      (container as HTMLElement).style.border = "none";
      (container as HTMLElement).style.background = "transparent";
      (container as HTMLElement).style.width = "100%";
      (container as HTMLElement).style.height = "100%";

      console.log("Checking Mapbox GL JS support...");
      if (!mapboxgl.supported({ failIfMajorPerformanceCaveat: false })) {
        console.error("WebGL not supported");
        setError("WebGL not supported in this browser/GPU.");
        return;
      }

      // Cleveland metro area bounds (includes suburbs)
      // Southwest corner to Northeast corner
      const clevelandBounds: mapboxgl.LngLatBoundsLike = [
        [-82.05, 41.25], // Southwest: past Lorain, south of Akron border
        [-81.35, 41.65], // Northeast: past Mentor, north to Lake Erie
      ];

      console.log("Creating Mapbox map...");
      let map: mapboxgl.Map;
      try {
        map = new mapboxgl.Map({
          container: container as HTMLElement,
          style: "mapbox://styles/mapbox/streets-v12",
          center: [-81.609, 41.501], // Cleveland, OH [lng, lat]
          zoom: 13.5, // Approximately 1000ft altitude
          attributionControl: true,
          maxBounds: clevelandBounds, // Restrict panning to Cleveland metro
          minZoom: 10, // Prevent zooming out too far
          maxZoom: 18, // Allow detailed street-level zoom
        });
        mapRef.current = map;
        console.log("Map created:", map);

        // Add move listener for location updates
        map.on("moveend", () => {
          if (locationUpdateTimeoutRef.current) {
            window.clearTimeout(locationUpdateTimeoutRef.current);
          }

          locationUpdateTimeoutRef.current = window.setTimeout(async () => {
            if (!onLocationChange) return;

            const center = map.getCenter();
            try {
              const response = await fetch(
                `https://api.mapbox.com/geocoding/v5/mapbox.places/${center.lng},${center.lat}.json?types=place,locality&access_token=${mapboxgl.accessToken}`,
              );
              const data = await response.json();

              if (data.features && data.features.length > 0) {
                const place = data.features[0].text;
                // Try to find state code
                const context = data.features[0].context || [];
                const region = context.find((c: any) =>
                  c.id.startsWith("region"),
                );
                const stateCode = region
                  ? region.short_code
                    ? region.short_code.replace("US-", "")
                    : region.text
                  : "";

                const locationString = stateCode
                  ? `${place}, ${stateCode}`
                  : place;
                onLocationChange(locationString);
              }
            } catch (err) {
              console.error("Error reverse geocoding:", err);
            }
          }, 1000); // Debounce 1s
        });

        // Add a small delay to check if canvas is added to DOM
        setTimeout(() => {
          const canvas = container.querySelector("canvas");
          console.log("Canvas element found:", canvas);
          if (canvas) {
            console.log("Canvas dimensions:", canvas.width, "x", canvas.height);
          }
          // Force resize after canvas is created
          map.resize();
          console.log("Map resized");
        }, 100);
      } catch (error) {
        console.error("Error creating map:", error);
        setError(`Failed to create map: ${error}`);
        return;
      }

      // Controls
      map.addControl(new mapboxgl.NavigationControl(), "top-right");
      map.addControl(new mapboxgl.ScaleControl({ unit: "imperial" }));

      const onStyleLoad = () => {
        console.log("Style loaded!");
        setDbg((d) => ({ ...d, styleLoads: d.styleLoads + 1 }));
        // Map may initialize in a hidden container; nudge layout multiple times
        map.resize();
        requestAnimationFrame(() => {
          map.resize();
          setTimeout(() => map.resize(), 100);
        });
        setRendered(true);
        setError(null);
      };

      const onData = () => {
        console.log("Data event fired");
        setDbg((d) => ({ ...d, dataLoads: d.dataLoads + 1 }));
      };
      const onDataLoading = () => {
        console.log("Data loading event fired");
        setDbg((d) => ({ ...d, dataLoading: d.dataLoading + 1 }));
      };

      // If there is a real problem (token/style/CSP), Mapbox will emit 'error'
      const onError = (e: { error?: { message?: string } }) => {
        console.error("Map error:", e);
        setError(e?.error?.message || "Map failed to load.");
      };

      map.on("style.load", onStyleLoad);
      map.on("data", onData);
      map.on("dataloading", onDataLoading);
      map.on("error", onError);

      console.log("Event listeners added to map");

      // Also try to trigger a render after a short delay to see if map is there
      setTimeout(() => {
        console.log("Forcing render check after 2 seconds");
        if (!rendered) {
          console.log("Map still not rendered, checking map state...");
          console.log("Map loaded:", map.loaded());
          console.log("Map style loaded:", map.isStyleLoaded());
          if (map.loaded() && map.isStyleLoaded()) {
            setRendered(true); // Force render since map is actually loaded
            setError(null);
          }
        }
      }, 2000);

      const fallback = setTimeout(() => {
        if (!rendered) {
          setRendered(true);
          setError(
            "Style took too long to finish. Check network (ad-block, firewall, CSP) for *.mapbox.com.",
          );
        }
      }, 8000);

      // Cleanup
      return () => {
        clearTimeout(fallback);
        map.off("style.load", onStyleLoad);
        map.off("data", onData);
        map.off("dataloading", onDataLoading);
        map.off("error", onError);
        map.remove();
        mapRef.current = null;
      };
    };

    // Start initialization with a small delay
    setTimeout(initMap, 50);
  }, [rendered]);

  useEffect(() => {
    if (!selectedLocation || !mapRef.current) {
      return;
    }

    const map = mapRef.current;
    const key = `${selectedLocation.name}-${selectedLocation.coordinates.latitude}-${selectedLocation.coordinates.longitude}`;

    if (lastLocationKeyRef.current === key) {
      return;
    }

    const fitToLocation = () => {
      if (!selectedLocation) {
        return;
      }

      try {
        const { bbox, coordinates } = selectedLocation;

        let boundsValid = false;
        let bounds: mapboxgl.LngLatBoundsLike | undefined;

        if (bbox) {
          bounds = [
            [bbox.min_lng, bbox.min_lat],
            [bbox.max_lng, bbox.max_lat],
          ];

          boundsValid =
            Number.isFinite(bbox.min_lng) &&
            Number.isFinite(bbox.min_lat) &&
            Number.isFinite(bbox.max_lng) &&
            Number.isFinite(bbox.max_lat) &&
            (Math.abs(bbox.max_lng - bbox.min_lng) > 0.0005 ||
              Math.abs(bbox.max_lat - bbox.min_lat) > 0.0005);
        }

        if (boundsValid && bounds) {
          map.fitBounds(bounds, {
            padding: 60,
            maxZoom: 15,
            duration: 900,
            easing: (t) => t * (2 - t),
          });
        } else {
          map.flyTo({
            center: [coordinates.longitude, coordinates.latitude],
            zoom: 14,
            duration: 900,
            essential: true,
          });
        }

        lastLocationKeyRef.current = key;
      } catch (err) {
        console.error("Failed to fit map to search result:", err);
        map.flyTo({
          center: [
            selectedLocation.coordinates.longitude,
            selectedLocation.coordinates.latitude,
          ],
          zoom: 14,
          duration: 900,
          essential: true,
        });
        lastLocationKeyRef.current = key;
      }
    };

    if (map.isStyleLoaded()) {
      fitToLocation();
      return;
    }

    const onStyleLoad = () => {
      fitToLocation();
    };

    map.once("style.load", onStyleLoad);

    return () => {
      map.off("style.load", onStyleLoad);
    };
  }, [selectedLocation]);

  return (
    <div className="map-wrapper">
      {!rendered && !error && (
        <div className="map-loading">
          <h3>Loading map...</h3>
          <p>Fetching style & tiles from Mapbox</p>
        </div>
      )}

      <div ref={containerRef} className="map-container" />

      {rendered && (
        <HeatmapToggle activeMode={heatmapMode} onToggle={setHeatmapMode} />
      )}
      {rendered && mapRef.current && (
        <WalkScoreDisplay
          map={mapRef.current}
          isVisible={heatmapMode === "walk"}
        />
      )}
      {rendered && mapRef.current && (
        <BikeScoreDisplay
          map={mapRef.current}
          isVisible={heatmapMode === "bike"}
        />
      )}
      {mapRef.current && <TransitScoreDisplay map={mapRef.current} />}
      {mapRef.current && <TransitStopsLayer map={mapRef.current} />}
      {mapRef.current && showNavigation && (
        <NavigationPanel map={mapRef.current} onClose={onNavigationClose} />
      )}

      {rendered && !error && (
        <div className="map-info">
          <div>
            <strong>Status:</strong> style loaded
          </div>
          <div>
            data: {dbg.dataLoads} | dataloading: {dbg.dataLoading}
          </div>
        </div>
      )}
    </div>
  );
};

export default Map;
