import React, { useEffect, useRef, useState } from "react";
import mapboxgl from "mapbox-gl";
import type { GeoJSONSource, Map as MapboxMap } from "mapbox-gl";
import "./TransitStopsLayer.css";

interface TransitStopsLayerProps {
  map: MapboxMap | null;
}

interface TransitStop {
  type: "Feature";
  geometry: {
    type: "Point";
    coordinates: [number, number];
  };
  properties: {
    stop_id: string;
    stop_code: string;
    stop_name: string;
    stop_desc: string | null;
    zone_id: string | null;
    stop_url: string;
    location_type: number;
    parent_station: string;
    wheelchair_boarding: number;
  };
}

interface TransitStopsResponse {
  type: "FeatureCollection";
  metadata: {
    generated_at: string;
    stop_count: number;
    source: string;
    filtered_count: number;
  };
  features: TransitStop[];
}

const TransitStopsLayer: React.FC<TransitStopsLayerProps> = ({ map }) => {
  const [visible, setVisible] = useState(true);
  const [loading, setLoading] = useState(false);
  const fetchTimeoutRef = useRef<number | null>(null);
  const layersAddedRef = useRef(false);
  const hasInitializedRef = useRef(false);

  useEffect(() => {
    if (!map) {
      console.log("TransitStopsLayer: No map yet");
      return;
    }
    
    if (hasInitializedRef.current) {
      return;
    }
    
    console.log("TransitStopsLayer: Initializing, isStyleLoaded:", map.isStyleLoaded());

    const addSourceAndLayers = () => {
      if (layersAddedRef.current) {
        console.log("TransitStopsLayer: Layers already added, skipping");
        return;
      }
      
      console.log("TransitStopsLayer: Adding source and layers NOW...");
      
      // Create icon programmatically using Canvas to avoid SVG loading issues
      if (!map.hasImage("bus-stop-icon")) {
        const width = 32;
        const height = 32;
        const canvas = document.createElement('canvas');
        canvas.width = width;
        canvas.height = height;
        const ctx = canvas.getContext('2d');
        
        if (ctx) {
          // Draw outer blue circle
          ctx.beginPath();
          ctx.arc(width / 2, height / 2, width / 2 - 2, 0, 2 * Math.PI);
          ctx.fillStyle = '#1565C0';
          ctx.fill();

          // Draw inner white circle
          ctx.beginPath();
          ctx.arc(width / 2, height / 2, width / 3, 0, 2 * Math.PI);
          ctx.fillStyle = 'white';
          ctx.fill();

          // Draw center blue circle
          ctx.beginPath();
          ctx.arc(width / 2, height / 2, width / 6, 0, 2 * Math.PI);
          ctx.fillStyle = '#1565C0';
          ctx.fill();
          
          const imageData = ctx.getImageData(0, 0, width, height);
          map.addImage("bus-stop-icon", imageData);
          console.log("TransitStopsLayer: Bus stop icon added to map");
        }
      } else {
        console.log("TransitStopsLayer: Icon already exists");
      }
      
      // Add the transit stops source if not exists
      if (!map.getSource("transit-stops")) {
        console.log("TransitStopsLayer: Adding source");
        map.addSource("transit-stops", {
          type: "geojson",
          data: {
            type: "FeatureCollection",
            features: [],
          },
          cluster: true,
          clusterMaxZoom: 14,
          clusterRadius: 50
        });
      }

      // Add clusters layer
      if (!map.getLayer("transit-stops-clusters")) {
        map.addLayer({
          id: "transit-stops-clusters",
          type: "circle",
          source: "transit-stops",
          filter: ["has", "point_count"],
          paint: {
            "circle-color": [
              "step",
              ["get", "point_count"],
              "#51bbd6",
              10,
              "#f1f075",
              30,
              "#f28cb1"
            ],
            "circle-radius": [
              "step",
              ["get", "point_count"],
              15,
              10,
              20,
              30,
              25
            ]
          }
        });
      }

      // Add cluster count layer
      if (!map.getLayer("transit-stops-cluster-count")) {
        map.addLayer({
          id: "transit-stops-cluster-count",
          type: "symbol",
          source: "transit-stops",
          filter: ["has", "point_count"],
          layout: {
            "text-field": "{point_count_abbreviated}",
            "text-font": ["DIN Offc Pro Medium", "Arial Unicode MS Bold"],
            "text-size": 12
          }
        });
      }

      // Add symbol layer for transit stops with icon
      if (!map.getLayer("transit-stops-icons")) {
        console.log("TransitStopsLayer: Adding icon layer");
        map.addLayer({
          id: "transit-stops-icons",
          type: "symbol",
          source: "transit-stops",
          filter: ["!", ["has", "point_count"]],
          layout: {
            "icon-image": "bus-stop-icon",
            "icon-size": [
              "interpolate",
              ["linear"],
              ["zoom"],
              10, 0.5,
              14, 0.8,
              18, 1.2
            ],
            "icon-allow-overlap": true,
            "icon-ignore-placement": true,
          },
          paint: {
            "icon-opacity": 0.9,
          },
        });
      }

      // Add labels for stops (visible at higher zoom levels)
      if (!map.getLayer("transit-stops-labels")) {
        console.log("TransitStopsLayer: Adding labels layer");
        map.addLayer({
          id: "transit-stops-labels",
          type: "symbol",
          source: "transit-stops",
          filter: ["!", ["has", "point_count"]],
          minzoom: 14,
          layout: {
            "text-field": ["get", "stop_name"],
            "text-size": 10,
            "text-offset": [0, 2],
            "text-anchor": "top",
            "text-max-width": 8,
            "text-optional": true,
          },
          paint: {
            "text-color": "#0d47a1",
            "text-halo-color": "#ffffff",
            "text-halo-width": 2,
          },
        });
      }

      layersAddedRef.current = true;
      hasInitializedRef.current = true;
      console.log("TransitStopsLayer: Layers ready ✓");

      // Fetch immediately after layers are added
      fetchTransitStops();
    };

    const fetchTransitStops = () => {
      if (!layersAddedRef.current) {
        console.log("TransitStopsLayer: Skipping fetch - layers not ready");
        return;
      }
      
      const bounds = map.getBounds();
      if (!bounds) {
        console.log("TransitStopsLayer: No bounds available");
        return;
      }

      const minLng = bounds.getWest().toFixed(6);
      const minLat = bounds.getSouth().toFixed(6);
      const maxLng = bounds.getEast().toFixed(6);
      const maxLat = bounds.getNorth().toFixed(6);

      const apiBase =
        import.meta.env.VITE_API_BASE_DEV || import.meta.env.VITE_API_BASE;
      const url = `${apiBase}/transit/stops?min_lat=${minLat}&max_lat=${maxLat}&min_lng=${minLng}&max_lng=${maxLng}&limit=1000`;

      console.log("TransitStopsLayer: Fetching from:", url);
      setLoading(true);

      fetch(url)
        .then((response) => {
          if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
          }
          return response.json();
        })
        .then((data: TransitStopsResponse) => {
          console.log(`TransitStopsLayer: Received ${data.features?.length || 0} stops`);
          setLoading(false);

          // Update the map source with new data
          const source = map.getSource("transit-stops") as GeoJSONSource;
          if (source) {
            source.setData(data);
            console.log("TransitStopsLayer: Data set on source ✓");
          } else {
            console.error("TransitStopsLayer: Source not found!");
          }
        })
        .catch((error) => {
          console.error("TransitStopsLayer: Error fetching stops:", error);
          setLoading(false);
        });
    };

    const onMoveEnd = () => {
      if (fetchTimeoutRef.current) {
        window.clearTimeout(fetchTimeoutRef.current);
      }
      fetchTimeoutRef.current = window.setTimeout(() => {
        fetchTransitStops();
      }, 300);
    };

    // Wait for style to load, then add layers
    const initializeLayers = () => {
      if (map.isStyleLoaded()) {
        console.log("TransitStopsLayer: Style is loaded, adding layers now");
        addSourceAndLayers();
      } else {
        console.log("TransitStopsLayer: Style not ready, waiting 100ms...");
        setTimeout(initializeLayers, 100);
      }
    };

    // Start initialization immediately
    initializeLayers();

    map.on("moveend", onMoveEnd);

    // Add click handler for stops
    const onStopClick = (e: mapboxgl.MapMouseEvent & { features?: mapboxgl.MapboxGeoJSONFeature[] }) => {
      if (!e.features || e.features.length === 0) return;

      const feature = e.features[0];
      const properties = feature.properties;
      const coordinates = (feature.geometry as GeoJSON.Point).coordinates.slice() as [number, number];

      const popupContent = `
        <div class="transit-stop-popup">
          <h4>${properties?.stop_name || "Transit Stop"}</h4>
          <p><strong>Stop ID:</strong> ${properties?.stop_id || "N/A"}</p>
          ${properties?.stop_code ? `<p><strong>Stop Code:</strong> ${properties.stop_code}</p>` : ""}
          ${properties?.wheelchair_boarding === 1 ? '<p>♿ Wheelchair Accessible</p>' : ""}
        </div>
      `;

      new mapboxgl.Popup({ offset: 15 })
        .setLngLat(coordinates)
        .setHTML(popupContent)
        .addTo(map);
    };

    map.on("click", "transit-stops-icons", onStopClick);

    // Inspect a cluster on click
    const onClusterClick = (e: mapboxgl.MapMouseEvent & { features?: mapboxgl.MapboxGeoJSONFeature[] }) => {
      if (!e.features || e.features.length === 0) return;
      
      const features = e.features;
      const clusterId = features[0].properties?.cluster_id;
      const source = map.getSource('transit-stops') as any;
      
      if (source && source.getClusterExpansionZoom) {
        source.getClusterExpansionZoom(
          clusterId,
          (err: any, zoom: number) => {
            if (err) return;

            map.easeTo({
              center: (features[0].geometry as any).coordinates,
              zoom: zoom
            });
          }
        );
      }
    };

    map.on('click', 'transit-stops-clusters', onClusterClick);

    map.on("mouseenter", "transit-stops-icons", () => {
      map.getCanvas().style.cursor = "pointer";
    });
    map.on("mouseleave", "transit-stops-icons", () => {
      map.getCanvas().style.cursor = "";
    });
    
    map.on("mouseenter", "transit-stops-clusters", () => {
      map.getCanvas().style.cursor = "pointer";
    });
    map.on("mouseleave", "transit-stops-clusters", () => {
      map.getCanvas().style.cursor = "";
    });

    return () => {
      if (fetchTimeoutRef.current) {
        window.clearTimeout(fetchTimeoutRef.current);
      }
      map.off("moveend", onMoveEnd);
      map.off("click", "transit-stops-icons", onStopClick);
      map.off("click", "transit-stops-clusters", onClusterClick);
    };
  }, [map]);

  // Toggle visibility
  useEffect(() => {
    if (!map || !layersAddedRef.current) return;

    const visibility = visible ? "visible" : "none";

    const layers = [
      "transit-stops-icons",
      "transit-stops-labels",
      "transit-stops-clusters",
      "transit-stops-cluster-count"
    ];

    layers.forEach(layer => {
      if (map.getLayer(layer)) {
        map.setLayoutProperty(layer, "visibility", visibility);
      }
    });
  }, [map, visible]);

  return (
    <div className="transit-layer-toggle">
      <button
        className={`transit-toggle-btn ${visible ? "active" : ""}`}
        onClick={() => setVisible(!visible)}
        title={visible ? "Hide transit stops" : "Show transit stops"}
      >
        🚌 {loading ? "Loading..." : visible ? "Hide stops" : "Show stops"}
      </button>
    </div>
  );
};

export default TransitStopsLayer;
