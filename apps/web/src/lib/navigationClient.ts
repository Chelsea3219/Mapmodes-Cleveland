import type { NavigationRoute, RouteRequest } from "../types/navigation";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ||
  "https://p98g6mous6.execute-api.us-east-2.amazonaws.com/dev";

export class NavigationClient {
  private baseUrl: string;

  constructor(baseUrl: string = API_BASE_URL) {
    this.baseUrl = baseUrl;
  }

  /**
   * Get full turn-by-turn walking directions
   */
  async getDirections(request: RouteRequest): Promise<NavigationRoute> {
    const params = new URLSearchParams({
      origin_lat: request.origin_lat.toString(),
      origin_lng: request.origin_lng.toString(),
      dest_lat: request.dest_lat.toString(),
      dest_lng: request.dest_lng.toString(),
    });

    const response = await fetch(
      `${this.baseUrl}/navigation/directions?${params}`,
    );

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || "Failed to fetch directions");
    }

    return response.json();
  }

  /**
   * Get quick route summary without turn-by-turn
   */
  async getRouteSummary(
    request: RouteRequest,
  ): Promise<NavigationRoute["summary"]> {
    const params = new URLSearchParams({
      origin_lat: request.origin_lat.toString(),
      origin_lng: request.origin_lng.toString(),
      dest_lat: request.dest_lat.toString(),
      dest_lng: request.dest_lng.toString(),
    });

    const response = await fetch(
      `${this.baseUrl}/navigation/route-summary?${params}`,
    );

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || "Failed to fetch route summary");
    }

    return response.json();
  }

  /**
   * Format distance in human-readable format
   */
  static formatDistance(meters: number): string {
    const miles = meters * 0.000621371;
    if (miles < 0.1) {
      const feet = meters * 3.28084;
      return `${Math.round(feet)} ft`;
    }
    return `${miles.toFixed(2)} mi`;
  }

  /**
   * Format duration in human-readable format
   */
  static formatDuration(seconds: number): string {
    if (seconds < 60) {
      return `${Math.round(seconds)} sec`;
    }
    const minutes = Math.floor(seconds / 60);
    const remainingSeconds = Math.round(seconds % 60);
    if (minutes < 60) {
      return remainingSeconds > 0
        ? `${minutes} min ${remainingSeconds} sec`
        : `${minutes} min`;
    }
    const hours = Math.floor(minutes / 60);
    const remainingMinutes = minutes % 60;
    return `${hours}h ${remainingMinutes}m`;
  }
}

export const navigationClient = new NavigationClient();
