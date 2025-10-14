import React, { useState, useEffect } from "react";
import "./WalkScoreDisplay.css";

interface WalkScoreDisplayProps {
  map: mapboxgl.Map | null;
}

const WalkScoreDisplay: React.FC<WalkScoreDisplayProps> = ({ map }) => {
  const [walkScore, setWalkScore] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!map) return;

    const fetchWalkScore = () => {
      setLoading(true);

      const bounds = map.getBounds();
      const minLng = bounds.getWest().toFixed(6);
      const minLat = bounds.getSouth().toFixed(6);
      const maxLng = bounds.getEast().toFixed(6);
      const maxLat = bounds.getNorth().toFixed(6);

      const apiBase =
        import.meta.env.VITE_API_BASE_DEV || import.meta.env.VITE_API_BASE;
      const url = `${apiBase}/heatmap/walk-scores?min_lng=${minLng}&min_lat=${minLat}&max_lng=${maxLng}&max_lat=${maxLat}&format=geojson`;

      fetch(url)
        .then((response) => response.json())
        .then((data) => {
          const scoreRange = data.metadata?.score_range || { min: 0, max: 0 };
          // displayed walkscore is the avg of min and max
          const avgScore = Math.round((scoreRange.min + scoreRange.max) / 2);
          setWalkScore(avgScore);
          setLoading(false);
        })
        .catch((err) => {
          console.error("Error fetching walk score:", err);
          setLoading(false);
        });
    };

    if (map.loaded()) {
      fetchWalkScore();
    }

    let timeoutId: number;
    const onMoveEnd = () => {
      clearTimeout(timeoutId);
      timeoutId = window.setTimeout(fetchWalkScore, 500);
    };

    map.on("moveend", onMoveEnd);

    return () => {
      map.off("moveend", onMoveEnd);
      clearTimeout(timeoutId);
    };
  }, [map]);

  if (loading || walkScore === null) {
    return null;
  }

  return (
    <div className="walkability-score-badge">
      <div className="score-icon">🚶</div>
      <div className="score-content">
        <div className="score-label">Walkability Score</div>
        <div className="score-value">{walkScore}</div>
      </div>
    </div>
  );
};

export default WalkScoreDisplay;
