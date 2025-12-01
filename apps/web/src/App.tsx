import { useState } from "react";
import "./App.css";
import Header from "./components/Header";
import Map from "./components/Map";
import SearchBar from "./components/SearchBar";
import type { SearchResult } from "./types/search";

function App() {
  const [selectedLocation, setSelectedLocation] = useState<SearchResult | null>(
    null,
  );
  const [showNavigation, setShowNavigation] = useState(false);
  const [currentLocation, setCurrentLocation] = useState("Cleveland, OH");

  const handleSearch = (query: string) => {
    console.log("Searching for:", query);
    // TODO: Implement search functionality
  };

  const handleLocationSelect = (result: SearchResult) => {
    setSelectedLocation(result);
  };

  const handleBuildPathClick = () => {
    setShowNavigation(true);
  };

  return (
    <div className="App">
      <Header location={currentLocation} onBuildPathClick={handleBuildPathClick} />

      <main className="main-content">
        <div className="map-section">
          <Map 
            selectedLocation={selectedLocation} 
            showNavigation={showNavigation}
            onNavigationClose={() => setShowNavigation(false)}
            onLocationChange={setCurrentLocation}
          />
          <SearchBar
            onSearch={handleSearch}
            onLocationSelect={handleLocationSelect}
            placeholder="Search for a location"
          />
          
          {!showNavigation && (
            <button
              className="navigation-toggle-btn"
              onClick={() => setShowNavigation(true)}
              title="Show Navigation"
            >
              🚶
            </button>
          )}
        </div>
      </main>
    </div>
  );
}

export default App;
