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

  const handleSearch = (query: string) => {
    console.log("Searching for:", query);
    // TODO: Implement search functionality
  };

  const handleLocationSelect = (result: SearchResult) => {
    setSelectedLocation(result);
  };

  return (
    <div className="App">
      <Header location="Cleveland, OH" />

      <main className="main-content">
        <div className="map-section">
          <Map selectedLocation={selectedLocation} showNavigation={showNavigation} />
          <SearchBar
            onSearch={handleSearch}
            onLocationSelect={handleLocationSelect}
            placeholder="Search for a location"
          />
          
          <button
            className="navigation-toggle-btn"
            onClick={() => setShowNavigation(!showNavigation)}
            title={showNavigation ? "Hide Navigation" : "Show Navigation"}
          >
            {showNavigation ? "🗺️" : "🚶"}
          </button>
        </div>
      </main>
    </div>
  );
}

export default App;
