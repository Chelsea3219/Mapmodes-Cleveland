import React, { useState, useEffect, useRef } from "react";
import type { Map as MapboxMap } from "mapbox-gl";
import "./TransitScoreDisplay.css";

interface TransitScoreDisplayProps {
  map: MapboxMap | null;
}

interface TransitScoreResponse {
  location: { lat: number; lng: number };
  transit_score: number;
  confidence: number;
  radius_meters: number;
  factors: {
    stop_proximity: number;
    route_coverage: number;
    closest_stop: number;
  };
  nearby_stop_count: number;
  nearby_stops: Array<{
    stop_id: string;
    stop_name: string;
    lat: number;
    lng: number;
    distance_meters: number;
  }>;
  nearby_routes: Array<{
    route_id: string;
    route_name: string;
    route_type: string;
  }>;
}

const TransitScoreDisplay: React.FC<TransitScoreDisplayProps> = ({ map }) => {
  const [transitScore, setTransitScore] = useState<number | null>(null);
  const [nearbyStopCount, setNearbyStopCount] = useState<number>(0);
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

    let initialTimeoutId: number | null = null;

    const fetchTransitScore = () => {
      const center = map.getCenter();
      if (!center || !isMountedRef.current) {
        return;
      }

      setLoading(true);

      const lat = center.lat.toFixed(6);
      const lng = center.lng.toFixed(6);

      const apiBase =
        import.meta.env.VITE_API_BASE_DEV || import.meta.env.VITE_API_BASE;
      const url = `${apiBase}/transit/score?lat=${lat}&lng=${lng}&radius=500`;

      console.log("Fetching transit score from:", url);

      fetch(url)
        .then((response) => {
          if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
          }
          return response.json();
        })
        .then((data: TransitScoreResponse) => {
          if (!isMountedRef.current) return;

          console.log("Received transit data:", data);
          setTransitScore(Math.round(data.transit_score));
          setNearbyStopCount(data.nearby_stop_count);
          setLoading(false);
        })
        .catch((error) => {
          console.error("Error fetching transit score:", error);
          if (isMountedRef.current) {
            setLoading(false);
          }
        });
    };

    const onMoveEnd = () => {
      // Debounce the fetch
      if (fetchTimeoutRef.current) {
        window.clearTimeout(fetchTimeoutRef.current);
      }
      fetchTimeoutRef.current = window.setTimeout(() => {
        fetchTransitScore();
      }, 500);
    };

    // Initial fetch with a delay
    initialTimeoutId = window.setTimeout(() => {
      fetchTransitScore();
    }, 1000);

    map.on("moveend", onMoveEnd);

    return () => {
      if (initialTimeoutId) {
        window.clearTimeout(initialTimeoutId);
      }
      if (fetchTimeoutRef.current) {
        window.clearTimeout(fetchTimeoutRef.current);
      }
      map.off("moveend", onMoveEnd);
    };
  }, [map]);

  const getScoreColor = (score: number): string => {
    if (score >= 70) return "#1565c0"; // Dark blue - Excellent
    if (score >= 50) return "#1976d2"; // Medium blue - Good
    if (score >= 25) return "#42a5f5"; // Light blue - Some Transit
    return "#90caf9"; // Very light blue - Minimal Transit
  };

  const getScoreDescription = (score: number): string => {
    if (score >= 90) return "Rider's Paradise";
    if (score >= 70) return "Excellent Transit";
    if (score >= 50) return "Good Transit";
    if (score >= 25) return "Some Transit";
    return "Minimal Transit";
  };

  if (transitScore === null && !loading) {
    return null;
  }

  return (
    <div className="transit-score-badge">
      <div className="transit-score-icon">🚌</div>
      <div className="transit-score-content">
        <div className="transit-score-label">Transit Score</div>
        {loading ? (
          <div className="transit-score-value loading">...</div>
        ) : (
          <>
            <div
              className="transit-score-value"
              style={{ color: getScoreColor(transitScore || 0) }}
            >
              {transitScore}
            </div>
            <div className="transit-score-description">
              {getScoreDescription(transitScore || 0)}
            </div>
            <div className="transit-score-stops">
              {nearbyStopCount} stops nearby
            </div>
          </>
        )}
      </div>
    </div>
  );
};

export default TransitScoreDisplay;
