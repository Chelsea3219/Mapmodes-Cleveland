import type { SearchResult } from "../types/search";

export interface SearchResponse {
  results: SearchResult[];
  total: number;
}

const DEFAULT_SEARCH_ENDPOINT =
  "https://p98g6mous6.execute-api.us-east-2.amazonaws.com/dev/search";

const trimTrailingSlash = (value: string) =>
  value.endsWith("/") ? value.slice(0, -1) : value;

export const resolveSearchEndpoint = (): string => {
  const envUrl = (import.meta.env.VITE_SEARCH_API_URL as string | undefined)?.trim();

  if (!envUrl) {
    return DEFAULT_SEARCH_ENDPOINT;
  }

  if (envUrl.startsWith("http://") || envUrl.startsWith("https://")) {
    return trimTrailingSlash(envUrl);
  }

  return trimTrailingSlash(envUrl);
};

export interface FetchSearchOptions {
  signal?: AbortSignal;
  includePois?: boolean;
  includeAddresses?: boolean;
  limit?: number;
}

export const fetchSearchResults = async (
  query: string,
  options: FetchSearchOptions = {},
): Promise<SearchResponse> => {
  const trimmedQuery = query.trim();
  if (!trimmedQuery) {
    return { results: [], total: 0 };
  }

  const endpoint = resolveSearchEndpoint();
  
  // Build query parameters
  const params = new URLSearchParams({
    q: encodeURIComponent(trimmedQuery),
  });
  
  // Add optional parameters
  if (options.limit !== undefined) {
    params.append('limit', options.limit.toString());
  }
  
  if (options.includePois !== undefined) {
    params.append('include_pois', options.includePois.toString());
  }
  
  if (options.includeAddresses !== undefined) {
    params.append('include_addresses', options.includeAddresses.toString());
  }
  
  const url = `${endpoint}?${params.toString()}`;

  const response = await fetch(url, {
    method: "GET",
    signal: options.signal,
  });

  if (!response.ok) {
    throw new Error(
      `Search request failed with status ${response.status} (${response.statusText})`,
    );
  }

  const data = (await response.json()) as SearchResponse;
  if (!Array.isArray(data.results)) {
    return { results: [], total: data?.total ?? 0 };
  }

  return {
    results: data.results,
    total: typeof data.total === "number" ? data.total : data.results.length,
  };
};
