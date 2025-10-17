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

const SearchBar: React.FC<SearchBarProps> = (props) => {
  const { onSearch, placeholder = "Search for a location" } = props;
  const [isActive, setIsActive] = useState(false);
  const [query, setQuery] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);
  const abortControllerRef = useRef<AbortController | null>(null);

  const logSearchPreview = useMemo(
    () =>
      debounce(async (value: string) => {
        if (value.trim().length < 2) {
          return;
        }

        if (abortControllerRef.current) {
          abortControllerRef.current.abort();
        }

        const controller = new AbortController();
        abortControllerRef.current = controller;

        try {
          const data = await fetchSearchResults(value, {
            signal: controller.signal,
          });
          console.debug(
            "[SearchBar] preview results:",
            data.total,
            "matches for",
            `"${value}"`,
          );
        } catch (error) {
          if ((error as Error).name === "AbortError") {
            return;
          }
          console.error("[SearchBar] preview fetch failed:", error);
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
      logSearchPreview.cancel();
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
      }
    };
  }, [logSearchPreview]);

  const handleFocus = () => {
    setIsActive(true);
  };

  const handleBlur = () => {
    if (query.trim() === "") {
      setIsActive(false);
    }
  };

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const value = e.target.value;
    setQuery(value);
    logSearchPreview(value);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (query.trim() && onSearch) {
      onSearch(query.trim());
    }
  };

  return (
    <div className={`search-bar-container ${isActive ? "active" : ""}`}>
      <form onSubmit={handleSubmit} className="search-form">
        <div className="search-input-wrapper">
          <span className="material-icons search-icon">search</span>
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={handleInputChange}
            onFocus={handleFocus}
            onBlur={handleBlur}
            placeholder={placeholder}
            className="search-input"
          />
        </div>
      </form>
    </div>
  );
};

export default SearchBar;
