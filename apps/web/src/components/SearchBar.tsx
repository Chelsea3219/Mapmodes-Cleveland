import React, { useState, useRef, useEffect, useMemo } from "react";
import type { SearchResult } from "../types/search";
import { debounce } from "../lib/debounce";
import { fetchSearchResults } from "../lib/searchClient";
import "./SearchBar.css";

interface SearchBarProps {
  onSearch?: (query: string) => void;
  onLocationSelect?: (result: SearchResult) => void;
  placeholder?: string;
}

interface FetchState {
  isLoading: boolean;
  error: string | null;
}

const SearchBar: React.FC<SearchBarProps> = (props) => {
  const { onSearch, onLocationSelect, placeholder = "Search for a location" } =
    props;

  const [isActive, setIsActive] = useState(false);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchResult[]>([]);
  const [showSuggestions, setShowSuggestions] = useState(false);
  const [highlightedIndex, setHighlightedIndex] = useState(-1);
  const [{ isLoading, error }, setFetchState] = useState<FetchState>({
    isLoading: false,
    error: null,
  });
  const [lastFetchedQuery, setLastFetchedQuery] = useState("");

  const inputRef = useRef<HTMLInputElement>(null);
  const abortControllerRef = useRef<AbortController | null>(null);

  const triggerSearch = useMemo(
    () =>
      debounce(async (value: string) => {
        const trimmed = value.trim();

        if (trimmed.length < 2) {
          setResults([]);
          setShowSuggestions(false);
          setFetchState({ isLoading: false, error: null });
          setHighlightedIndex(-1);
          setLastFetchedQuery("");
          if (abortControllerRef.current) {
            abortControllerRef.current.abort();
            abortControllerRef.current = null;
          }
          return;
        }

        if (abortControllerRef.current) {
          abortControllerRef.current.abort();
        }

        const controller = new AbortController();
        abortControllerRef.current = controller;

        setFetchState({ isLoading: true, error: null });

        try {
          const data = await fetchSearchResults(trimmed, {
            signal: controller.signal,
          });

          setResults(data.results);
          setShowSuggestions(true);
          setHighlightedIndex(data.results.length > 0 ? 0 : -1);
          setLastFetchedQuery(trimmed);
          setFetchState({ isLoading: false, error: null });
        } catch (err) {
          if ((err as Error).name === "AbortError") {
            return;
          }
          console.error("[SearchBar] search request failed:", err);
          setResults([]);
          setShowSuggestions(true);
          setHighlightedIndex(-1);
          setFetchState({
            isLoading: false,
            error: "Unable to fetch locations right now.",
          });
        }
      }, 250),
    [],
  );

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      // Focus search bar when user starts typing (excluding special keys)
      if (
        !isActive &&
        event.key.length === 1 &&
        !event.metaKey &&
        !event.ctrlKey &&
        !event.altKey
      ) {
        setIsActive(true);
        inputRef.current?.focus();
      }
    };

    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [isActive]);

  useEffect(() => {
    return () => {
      triggerSearch.cancel();
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
        abortControllerRef.current = null;
      }
    };
  }, [triggerSearch]);

  const handleFocus = () => {
    setIsActive(true);
    if (results.length > 0) {
      setShowSuggestions(true);
    }
  };

  const handleBlur = () => {
    window.setTimeout(() => {
      if (query.trim() === "") {
        setIsActive(false);
      }
      setShowSuggestions(false);
    }, 120);
  };

  const handleInputChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    const value = event.target.value;
    setQuery(value);
    triggerSearch(value);
  };

  const handleSelect = (result: SearchResult) => {
    setQuery(result.name || lastFetchedQuery || "");
    setShowSuggestions(false);
    setHighlightedIndex(-1);
    onLocationSelect?.(result);
  };

  const getResultIcon = (result: SearchResult): string => {
    switch (result.feature_type) {
      case "poi":
        return "place";
      case "address":
        return "home";
      case "street":
        return "route";
      case "neighborhood":
      case "locality":
        return "location_city";
      case "place":
        return "location_on";
      default:
        return "location_on";
    }
  };

  const getResultSubtext = (result: SearchResult): string => {
    // For POIs, show category and location
    if (result.feature_type === "poi" && result.poi_category) {
      const location = result.context?.place || result.place_formatted || "Cleveland, OH";
      return `${result.poi_category} • ${location}`;
    }
    
    // For addresses, show the full address
    if (result.feature_type === "address" && result.full_address) {
      return result.full_address;
    }
    
    // For streets, show street + neighborhood/place
    if (result.feature_type === "street") {
      const parts = [];
      if (result.context?.neighborhood) parts.push(result.context.neighborhood);
      if (result.context?.place) parts.push(result.context.place);
      return parts.length > 0 ? parts.join(", ") : result.place_formatted || "Cleveland, OH";
    }
    
    // Default: use place_formatted
    return result.place_formatted || "Cleveland, OH";
  };

  const handleSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    const trimmed = query.trim();
    if (!trimmed) {
      return;
    }

    if (highlightedIndex >= 0 && highlightedIndex < results.length) {
      handleSelect(results[highlightedIndex]);
      return;
    }

    onSearch?.(trimmed);
  };

  const handleKeyDown = (event: React.KeyboardEvent<HTMLInputElement>) => {
    if (!showSuggestions || results.length === 0) {
      if (event.key === "Enter") {
        onSearch?.(query.trim());
      }
      return;
    }

    if (event.key === "ArrowDown") {
      event.preventDefault();
      setHighlightedIndex((prev) =>
        prev < results.length - 1 ? prev + 1 : 0,
      );
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setHighlightedIndex((prev) =>
        prev > 0 ? prev - 1 : results.length - 1,
      );
    } else if (event.key === "Enter") {
      event.preventDefault();
      if (highlightedIndex >= 0 && highlightedIndex < results.length) {
        handleSelect(results[highlightedIndex]);
      }
    } else if (event.key === "Escape") {
      event.preventDefault();
      setShowSuggestions(false);
    }
  };

  return (
    <div className={`search-bar-container ${isActive ? "active" : ""}`}>
      <form onSubmit={handleSubmit} className="search-form" role="search">
        <div className="search-input-wrapper">
          <span className="material-icons search-icon" aria-hidden="true">
            search
          </span>
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={handleInputChange}
            onFocus={handleFocus}
            onBlur={handleBlur}
            onKeyDown={handleKeyDown}
            placeholder={placeholder}
            className="search-input"
            aria-autocomplete="list"
            aria-expanded={showSuggestions}
            aria-controls="search-suggestions"
            aria-activedescendant={
              highlightedIndex >= 0
                ? `search-suggestion-${highlightedIndex}`
                : undefined
            }
          />
        </div>
      </form>

      {showSuggestions && (
        <div
          id="search-suggestions"
          role="listbox"
          className="suggestions-panel"
        >
          {isLoading && (
            <div className="suggestion-item muted">Searching...</div>
          )}

          {!isLoading && error && (
            <div className="suggestion-item error">{error}</div>
          )}

          {!isLoading &&
            !error &&
            results.map((result, index) => (
              <button
                key={`${result.mapbox_id}-${index}`}
                id={`search-suggestion-${index}`}
                type="button"
                role="option"
                aria-selected={highlightedIndex === index}
                className={`suggestion-item${
                  highlightedIndex === index ? " highlighted" : ""
                }`}
                onMouseDown={(event) => event.preventDefault()}
                onMouseEnter={() => setHighlightedIndex(index)}
                onClick={() => handleSelect(result)}
              >
                <span className="material-icons suggestion-icon" aria-hidden="true">
                  {getResultIcon(result)}
                </span>
                <div className="suggestion-content">
                  <div className="suggestion-name">{result.name}</div>
                  <div className="suggestion-meta">
                    {getResultSubtext(result)}
                  </div>
                </div>
              </button>
            ))}

          {!isLoading &&
            !error &&
            results.length === 0 &&
            query.trim().length >= 2 && (
              <div className="suggestion-item muted">No matches found.</div>
            )}
        </div>
      )}
    </div>
  );
};

export default SearchBar;
