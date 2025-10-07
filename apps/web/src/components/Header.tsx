import React from 'react';
import './Header.css';

interface HeaderProps {
  location?: string;
}

const Header: React.FC<HeaderProps> = ({ location = "Cleveland, OH" }) => {
  return (
    <header className="main-header">
      <div className="header-container">
        <div className="header-left">
          <h1 className="logo-text">MapsModes</h1>
        </div>
        <div className="header-right">
          <span className="build-path-label">Build Path</span>
          <div className="location-badge">
            {location} - 12mi
          </div>
        </div>
      </div>
    </header>
  );
};

export default Header;
