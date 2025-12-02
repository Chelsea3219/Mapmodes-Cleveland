import React, { useState, useEffect, useRef } from "react";
import "./LocationSearchInput.css";

interface SearchResult {
  name: string;
  mapbox_id: string;
  feature_type: string;
  address?: string;
  full_address?: string;
  place_formatted?: string;
  coordinates: {
    latitude: number;
    longitude: number;
  };
  context?: {
    place?: string;
    region?: string;
  };
}

interface LocationSearchInputProps {
  id: string;
  label: string;
  icon: string;
  placeholder: string;
  value: string;
  onChange: (value: string, coords?: { lat: number; lng: number }) => void;
  onUseCurrentLocation?: () => void;
}

const LocationSearchInput: React.FC<LocationSearchInputProps> = ({
  id,
  label,
  icon,
  placeholder,
  value,
  onChange,
  onUseCurrentLocation,
}) => {
  const [searchResults, setSearchResults] = useState<SearchResult[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [showDropdown, setShowDropdown] = useState(false);
  const [selectedCoords, setSelectedCoords] = useState<{ lat: number; lng: number } | null>(null);
  const searchTimeoutRef = useRef<number | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const dropdownRef = useRef<HTMLDivElement>(null);

  // Close dropdown when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (
        dropdownRef.current &&
        !dropdownRef.current.contains(event.target as Node) &&
        inputRef.current &&
        !inputRef.current.contains(event.target as Node)
      ) {
        setShowDropdown(false);
      }
    };

    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  // Search for locations as user types
  useEffect(() => {
    // Clear previous timeout
    if (searchTimeoutRef.current) {
      window.clearTimeout(searchTimeoutRef.current);
    }

    // Don't search if value is empty or if we already selected a location
    if (!value || value.length < 2 || selectedCoords) {
      setSearchResults([]);
      setShowDropdown(false);
      return;
    }

    // Debounce search
    searchTimeoutRef.current = window.setTimeout(async () => {
      setIsLoading(true);
      try {
        const apiBase =
          import.meta.env.VITE_API_BASE_DEV || import.meta.env.VITE_API_BASE;
        const response = await fetch(
          `${apiBase}/search?q=${encodeURIComponent(value)}&limit=5`
        );

        if (response.ok) {
          const data = await response.json();
          setSearchResults(data.results || []);
          setShowDropdown(data.results && data.results.length > 0);
        }
      } catch (error) {
        console.error("Search error:", error);
        setSearchResults([]);
      } finally {
        setIsLoading(false);
      }
    }, 300);

    return () => {
      if (searchTimeoutRef.current) {
        window.clearTimeout(searchTimeoutRef.current);
      }
    };
  }, [value, selectedCoords]);

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const newValue = e.target.value;
    setSelectedCoords(null); // Clear selected coords when user types
    onChange(newValue);
  };

  const handleSelectResult = (result: SearchResult) => {
    const coords = {
      lat: result.coordinates.latitude,
      lng: result.coordinates.longitude,
    };
    setSelectedCoords(coords);
    setShowDropdown(false);
    setSearchResults([]);
    
    // Use the best available display name
    const displayName = result.full_address || result.name;
    onChange(displayName, coords);
  };

  const handleFocus = () => {
    if (searchResults.length > 0 && !selectedCoords) {
      setShowDropdown(true);
    }
  };

  const getResultSubtitle = (result: SearchResult): string => {
    if (result.place_formatted) {
      return result.place_formatted;
    }
    if (result.context) {
      const parts = [];
      if (result.context.place) parts.push(result.context.place);
      if (result.context.region) parts.push(result.context.region);
      return parts.join(", ");
    }
    return result.feature_type;
  };

  return (
    <div className="location-search-input">
      <label htmlFor={id}>{label}</label>
      <div className="input-wrapper">
        <span className="input-icon">{icon}</span>
        <input
          ref={inputRef}
          id={id}
          type="text"
          placeholder={placeholder}
          value={value}
          onChange={handleInputChange}
          onFocus={handleFocus}
          autoComplete="off"
        />
        {isLoading && <span className="loading-indicator">⏳</span>}
        {selectedCoords && <span className="selected-indicator">✓</span>}
      </div>

      {onUseCurrentLocation && (
        <button
          type="button"
          className="use-current-location"
          onClick={onUseCurrentLocation}
        >
          📍 Use my location
        </button>
      )}

      {showDropdown && searchResults.length > 0 && (
        <div ref={dropdownRef} className="search-dropdown">
          {searchResults.map((result) => (
            <div
              key={result.mapbox_id}
              className="search-result-item"
              onClick={() => handleSelectResult(result)}
            >
              <div className="result-icon">
                {result.feature_type === "poi" ? "📍" : 
                 result.feature_type === "address" ? "🏠" : 
                 result.feature_type === "neighborhood" ? "🏘️" : "📌"}
              </div>
              <div className="result-content">
                <div className="result-name">{result.name}</div>
                <div className="result-subtitle">{getResultSubtitle(result)}</div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export default LocationSearchInput;
