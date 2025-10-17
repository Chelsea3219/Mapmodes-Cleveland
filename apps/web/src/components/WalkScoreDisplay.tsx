import React, { useState, useEffect, useRef } from "react";
import mapboxgl from "mapbox-gl";
import "./WalkScoreDisplay.css";

interface WalkScoreDisplayProps {
  map: mapboxgl.Map | null;
}

const WalkScoreDisplay: React.FC<WalkScoreDisplayProps> = ({ map }) => {
  const [walkScore, setWalkScore] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const fetchTimeoutRef = useRef<number | null>(null);
  const isMountedRef = useRef(true);

  useEffect(() => {
    isMountedRef.current = true;
    return () => {
      isMountedRef.current = false;
    };
  }, []);

  useEffect(() => {
    if (!map) return;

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

          // walkscore heatmap
          if (map.getSource("walk-score-lines")) {
            (
              map.getSource("walk-score-lines") as mapboxgl.GeoJSONSource
            ).setData(data);
          } else {
            map.addSource("walk-score-lines", {
              type: "geojson",
              data: data,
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
                  50,
                  "#ff4500",
                  100,
                  "#ffa500",
                  150,
                  "#ffff00",
                  200,
                  "#90ee90",
                  250,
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
      const initialTimeoutId = window.setTimeout(fetchWalkScore, 1000);
      return () => {
        window.clearTimeout(initialTimeoutId);
      };
    } else {
      map.once("load", () => {
        const initialTimeoutId = window.setTimeout(fetchWalkScore, 1000);
        map.on("moveend", onMoveEnd);
      });
    }

    map.on("moveend", onMoveEnd);

    return () => {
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
