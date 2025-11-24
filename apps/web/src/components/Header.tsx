import React from "react";
import "./Header.css";

interface HeaderProps {
  location?: string;
  onBuildPathClick?: () => void;
}

const Header: React.FC<HeaderProps> = ({ location = "Cleveland, OH", onBuildPathClick }) => {
  return (
    <header className="main-header">
      <div className="header-container">
        <div className="header-left">
          <h1 className="logo-text">MapsModes</h1>
        </div>
        <div className="header-right">
          <button 
            className="build-path-button" 
            onClick={onBuildPathClick}
            title="Click to build a walking route"
          >
            🚶 Build Path
          </button>
          <div className="location-badge">{location} - 12mi</div>
        </div>
      </div>
    </header>
  );
};

export default Header;
