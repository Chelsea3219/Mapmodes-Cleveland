import React, { useState, useEffect, useRef } from "react";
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
      const url = `${apiBase}/heatmap/walk-scores?min_lng=${minLng}&min_lat=${minLat}&max_lng=${maxLng}&max_lat=${maxLat}&format=geojson`;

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
          setWalkScore(avgScore);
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

    // Initial fetch
    const initialTimeoutId = window.setTimeout(fetchWalkScore, 1000);

    map.on("moveend", onMoveEnd);

    return () => {
      map.off("moveend", onMoveEnd);
      window.clearTimeout(initialTimeoutId);
      if (fetchTimeoutRef.current !== null) {
        window.clearTimeout(fetchTimeoutRef.current);
      }
    };
  }, [map]);

  // ALWAYS SHOW THE BADGE - NEVER RETURN NULL
  return (
    <div className="walkability-score-badge">
      <div className="score-icon">🚶</div>
      <div className="score-content">
        <div className="score-label">Walkability Score</div>
        <div className="score-value">
          {walkScore !== null ? walkScore : "..."}
        </div>
      </div>
    </div>
  );
};

export default WalkScoreDisplay;
