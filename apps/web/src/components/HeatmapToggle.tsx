import React from "react";
import "./HeatmapToggle.css";

export type HeatmapMode = "walk" | "bike";

interface HeatmapToggleProps {
  activeMode: HeatmapMode;
  onToggle: (mode: HeatmapMode) => void;
}

const HeatmapToggle: React.FC<HeatmapToggleProps> = ({
  activeMode,
  onToggle,
}) => {
  return (
    <div className="heatmap-toggle">
      <div className="toggle-label">Heatmap View</div>
      <div className="toggle-buttons">
        <button
          className={`toggle-btn ${activeMode === "walk" ? "active" : ""}`}
          onClick={() => onToggle("walk")}
          title="Show Walkability Heatmap"
        >
          <span className="toggle-icon">🚶</span>
          <span className="toggle-text">Walk</span>
        </button>
        <button
          className={`toggle-btn ${activeMode === "bike" ? "active" : ""}`}
          onClick={() => onToggle("bike")}
          title="Show Bikeability Heatmap"
        >
          <span className="toggle-icon">🚴</span>
          <span className="toggle-text">Bike</span>
        </button>
      </div>
    </div>
  );
};

export default HeatmapToggle;
