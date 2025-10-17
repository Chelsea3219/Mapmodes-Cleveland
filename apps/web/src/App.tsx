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
          <Map selectedLocation={selectedLocation} />
          <SearchBar
            onSearch={handleSearch}
            onLocationSelect={handleLocationSelect}
            placeholder="Search for a location"
          />
        </div>
      </main>
    </div>
  );
}

export default App;
