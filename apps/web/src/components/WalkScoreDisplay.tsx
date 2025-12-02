import React, { useState, useEffect, useRef } from "react";
import type { GeoJSONSource, Map as MapboxMap } from "mapbox-gl";
import "./WalkScoreDisplay.css";

interface WalkScoreDisplayProps {
  map: MapboxMap | null;
  isVisible?: boolean;
}

const WalkScoreDisplay: React.FC<WalkScoreDisplayProps> = ({
  map,
  isVisible = true,
}) => {
  const [walkScore, setWalkScore] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const fetchTimeoutRef = useRef<number | null>(null);
  const isMountedRef = useRef(true);
  const allFeaturesRef = useRef<any[]>([]);

  useEffect(() => {
    isMountedRef.current = true;
    return () => {
      isMountedRef.current = false;
    };
  }, []);

  // Control layer visibility based on isVisible prop
  useEffect(() => {
    if (!map) return;

    const updateVisibility = () => {
      if (map.getLayer("walk-score-lines-layer")) {
        map.setLayoutProperty(
          "walk-score-lines-layer",
          "visibility",
          isVisible ? "visible" : "none",
        );
      }
    };

    if (map.isStyleLoaded()) {
      updateVisibility();
    } else {
      map.once("style.load", updateVisibility);
    }
  }, [map, isVisible]);

  // hash from start and end coordinates
  const getCoordHash = (coords: number[][]) => {
    const first = coords[0];
    const last = coords[coords.length - 1];
    return `${first[0].toFixed(6)},${first[1].toFixed(6)}-${last[0].toFixed(6)},${last[1].toFixed(6)}`;
  };

  useEffect(() => {
    if (!map) return;

    let initialTimeoutId: number | null = null;

    const fetchWalkScore = () => {
      const bounds = map.getBounds();
      if (!bounds || !isMountedRef.current) {
        return;
      }

      setLoading(true);

      const minLng = bounds.getWest().toFixed(6);
      const minLat = bounds.getSouth().toFixed(6);
      const maxLng = bounds.getEast().toFixed(6);
      const maxLat = bounds.getNorth().toFixed(6);

      const apiBase =
        import.meta.env.VITE_API_BASE_DEV || import.meta.env.VITE_API_BASE;
      const url = `${apiBase}/heatmap/walk-scores?min_lng=${minLng}&min_lat=${minLat}&max_lng=${maxLng}&max_lat=${maxLat}&format=geojson&geometry_type=full`;

      console.log("Fetching walk score from:", url);

      fetch(url)
        .then((response) => {
          if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
          }
          return response.json();
        })
        .then((data) => {
          if (!isMountedRef.current) return;

          console.log("Received data:", data);

          const scoreRange = data.metadata?.score_range || { min: 0, max: 0 };
          const avgScore = Math.round((scoreRange.min + scoreRange.max) / 2);
          console.log("Calculated walk score:", avgScore);
          console.log("Score range:", scoreRange);
          setWalkScore(avgScore);

          const newFeatures = data.features || [];
          const existingHashes = new Set(
            allFeaturesRef.current.map((f) =>
              getCoordHash(f.geometry.coordinates),
            ),
          );

          const uniqueNewFeatures = newFeatures.filter((f: any) => {
            const hash = getCoordHash(f.geometry.coordinates);
            return !existingHashes.has(hash);
          });

          allFeaturesRef.current = [
            ...allFeaturesRef.current,
            ...uniqueNewFeatures,
          ];
          console.log(
            `Added ${uniqueNewFeatures.length} new features. Total: ${allFeaturesRef.current.length}`,
          );

          // update map with all features
          const allData = {
            type: "FeatureCollection" as const,
            features: allFeaturesRef.current,
          };

          if (map.getSource("walk-score-lines")) {
            (map.getSource("walk-score-lines") as GeoJSONSource).setData(
              allData,
            );
          } else {
            map.addSource("walk-score-lines", {
              type: "geojson",
              data: allData,
            });

            map.addLayer({
              id: "walk-score-lines-layer",
              type: "line",
              source: "walk-score-lines",
              paint: {
                "line-color": [
                  "interpolate",
                  ["linear"],
                  ["get", "walk_score"],
                  0,
                  "#ff0000",
                  10,
                  "#ff4500",
                  20,
                  "#ffa500",
                  40,
                  "#ffff00",
                  60,
                  "#90ee90",
                  80,
                  "#00ff00",
                ],
                "line-width": [
                  "interpolate",
                  ["linear"],
                  ["zoom"],
                  12,
                  2,
                  16,
                  4,
                  20,
                  8,
                ],
                "line-opacity": 0.8,
              },
            });
          }

          setLoading(false);
        })
        .catch((err) => {
          if (!isMountedRef.current) return;
          console.error("Error fetching walk score:", err);
          setLoading(false);
        });
    };

    const onMoveEnd = () => {
      if (fetchTimeoutRef.current !== null) {
        window.clearTimeout(fetchTimeoutRef.current);
      }

      fetchTimeoutRef.current = window.setTimeout(() => {
        fetchWalkScore();
      }, 500);
    };

    // wait for map to load before adding layers
    if (map.loaded()) {
      initialTimeoutId = window.setTimeout(fetchWalkScore, 1000);
      map.on("moveend", onMoveEnd);
    } else {
      map.once("load", () => {
        initialTimeoutId = window.setTimeout(fetchWalkScore, 1000);
        map.on("moveend", onMoveEnd);
      });
    }

    return () => {
      if (initialTimeoutId !== null) {
        window.clearTimeout(initialTimeoutId);
      }

      map.off("moveend", onMoveEnd);

      if (fetchTimeoutRef.current !== null) {
        window.clearTimeout(fetchTimeoutRef.current);
      }

      if (map.getLayer("walk-score-lines-layer")) {
        map.removeLayer("walk-score-lines-layer");
      }
      if (map.getSource("walk-score-lines")) {
        map.removeSource("walk-score-lines");
      }
    };
  }, [map]);

  return (
    <div className="walkability-score-badge">
      <div className="score-icon">🚶</div>
      <div className="score-content">
        <div className="score-label">Walkability Score</div>
        <div className="score-value">
          {loading ? "..." : walkScore !== null ? walkScore : "..."}
        </div>
      </div>
    </div>
  );
};

export default WalkScoreDisplay;
