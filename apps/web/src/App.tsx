import "./App.css";
import Header from "./components/Header";
import Map from "./components/Map";
import SearchBar from "./components/SearchBar";

function App() {
  const handleSearch = (query: string) => {
    console.log("Searching for:", query);
    // TODO: Implement search functionality
  };

  return (
    <div className="App">
      <Header location="Cleveland, OH" />

      <main className="main-content">
        <div className="map-section">
          <Map />
          <SearchBar
            onSearch={handleSearch}
            placeholder="Search for a location"
          />
        </div>
      </main>
    </div>
  );
}

export default App;
