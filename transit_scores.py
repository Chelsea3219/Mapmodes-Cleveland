import osmnx as ox
import networkx as nx
import geopandas as gpd
import pandas as pd
from shapely.geometry import Point

#df1 = pd.read_csv('cleveland_osm_nodes.csv')
#df2 = pd.read_csv('final_walk_scores.csv')

#combined_df = pd.concat([df1, df2], axis=1)

#combined_df.to_csv('cle_walk_scores.csv', index=False)

G = ox.graph_from_place('Cleveland, Ohio, USA', network_type='walk')
nodes = ox.graph_to_gdfs(G, edges=False)

segs = pd.read_csv("C:/Users/tdan1/final_proj/street_segments.csv")
print(segs.head(10))
corners = pd.concat([segs['id_start'], segs['id_end']])
corners = pd.DataFrame({'unique_corners': corners.unique()})

corners['coords'] = None

# Iterate and modify values
nodes.index = nodes.index.astype(int)

coords = []

for idx, corner_id in corners["unique_corners"].items():

    # Skip IDs not present in the graph
    if corner_id not in nodes.index:
        coords.append(None)
        continue
    
    # Lookup
    node = nodes.loc[corner_id]
    coords.append(f"({node['y']} {node['x']})")

corners["coords"] = coords

all_coords = corners["coords"].tolist()
all_coords = [
    tuple(map(float, coord.strip("()").split()))
    for coord in corners["coords"]
    if coord is not None
]

def walk_scores(
    coords,
    place="Cleveland, Ohio, USA",
    minutes=20,
    walk_speed_m_per_min=5000/60,  # 5 km/h
    distance_weights=None
):
    if distance_weights is None:
        distance_weights = {}  # default empty, user must supply
    
    # walking graph
    G = ox.graph_from_place(place, network_type="walk")
    
    # collect amenities
    tags = {
        "amenity": ["ferry_terminal", "bus_station"],
        "building": ["train_station"],
        "highway": ["bus_stop"],
        "public_transport": ["platform"], 
        "railway": ["station", "halt"]
    }
    amenities = ox.features_from_place(place, tags)
    
    # centroids for polygons/lines
    if amenities.crs.is_geographic:
        amenities = amenities.to_crs(epsg=3857)  # Web Mercator
    amenities["geometry"] = amenities.geometry.centroid
    
    # snap to graph
    amenities["nearest_node"] = ox.distance.nearest_nodes(
        G, X=amenities.geometry.x, Y=amenities.geometry.y
    )
    
    all_amenities = ox.features_from_place(place, tags)

# Project and centroid once
    if all_amenities.crs.is_geographic:
        all_amenities = all_amenities.to_crs(epsg=3857)
    all_amenities["geometry"] = all_amenities.geometry.centroid

    cutoff_dist = minutes * walk_speed_m_per_min
    results = []

    i = 1
    for (lat, lon) in coords:
        print(i)
        i = i+1
        node = ox.distance.nearest_nodes(G, X=lon, Y=lat)

        # get local buffer around the address (2 km = 2000m, tune as you like)
        point = gpd.GeoSeries([Point(lon, lat)], crs="EPSG:4326").to_crs(epsg=3857)
        buffer = point.buffer(2000)

        local_amenities = all_amenities[all_amenities.geometry.within(buffer.iloc[0])].copy()

        # Safely modify
        local_amenities["geometry"] = local_amenities.geometry.centroid
        local_amenities = local_amenities.to_crs(epsg=4326)

        # ensure everything is centroids and projected properly
        if local_amenities.crs.is_geographic:
            local_amenities = local_amenities.to_crs(epsg=3857)
        local_amenities["geometry"] = local_amenities.geometry.centroid
        local_amenities = local_amenities.to_crs(epsg=4326)


        if local_amenities.empty:
            print(f"⚠️ Skipping polygon {i}, no amenities found")
            continue
        # snap amenities to graph
        local_amenities["nearest_node"] = ox.distance.nearest_nodes(
            G,
            X=local_amenities.geometry.x,
            Y=local_amenities.geometry.y
        )

        # compute travel times from this address
        lengths = nx.single_source_dijkstra_path_length(
            G, node, cutoff=cutoff_dist, weight="length"
        )

        local_amenities["dist_m"] = local_amenities["nearest_node"].map(lengths)
        nearby = local_amenities.dropna(subset=["dist_m"])

        score = 0
        for _, row in nearby.iterrows():
            dist_min = row["dist_m"] / walk_speed_m_per_min

            # determine amenity type
            amenity_type = None
            for col in ["amenity", "shop", "tourism"]:
                if pd.notna(row.get(col)):
                    amenity_type = row[col]
                    break

            if amenity_type and amenity_type in distance_weights:
                rules = distance_weights[amenity_type]
                for cutoff, w in sorted(rules.items()):
                    if dist_min <= cutoff:
                        score += w
                        break

        results.append({"score": score})
    
    return pd.DataFrame(results)


distance_weights = {
    "ferry_terminal":  {1: 10, 3: 8, 5: 6, 10: 2, 20: 1},
    "bus_station":  {1: 25, 3: 20, 5: 15, 8: 12, 10: 10, 12: 8, 15: 5, 20: 2, 25: 1},
    "train_station":  {1: 30, 3: 25, 5: 20, 8: 15, 10: 14, 12: 10, 15: 9, 20: 5, 25: 2, 30: 1}
}

df_scores = walk_scores(all_coords, place="Cleveland, Ohio, USA", minutes=20, distance_weights=distance_weights)
df_scores.to_csv("final_transit_scores.csv")