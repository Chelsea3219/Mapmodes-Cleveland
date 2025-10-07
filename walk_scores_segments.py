import osmnx as ox
import networkx as nx
import geopandas as gpd
import pandas as pd
from shapely.geometry import Point

df1 = pd.read_csv('cleveland_osm_nodes.csv')
df2 = pd.read_csv('final_walk_scores.csv')

combined_df = pd.concat([df1, df2], axis=1)

combined_df.to_csv('cle_walk_scores.csv', index=False)

G = ox.graph_from_place('Cleveland, Ohio, USA', network_type='walk')
nodes = ox.graph_to_gdfs(G, edges=False)

segs = pd.read_csv("street_segments.csv")
corners = pd.concat([segs['id_start'], segs['id_end']])
corners = pd.DataFrame({'unique_corners': corners.unique()})

corners['coords'] = None

# Iterate and modify values
for index, row in corners.iterrows(): 
    # Assign values to new columns based on row-wise logic
    node_location = nodes.loc[row["unique_corners"], ['x', 'y']]
    corners.loc[index, 'coords'] = f"({node_location['y']} {node_location['x']})"

all_coords = corners["coords"].tolist()
all_coords = [
    tuple(map(float, coord.strip("()").split()))
    for coord in all_coords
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
        "amenity": ["bar", "biergarten", "cafe", "fast_food", "food_court", "ice_cream", "pub", "restaurant", "college", "kindergarten", "language_school", "library", "dancing_school", "research_institute", "music_school", "school", "university", "ferry_terminal", "bus_station", "atm", "bank", "clinic", "dentist", "doctors", "hospital", "pharmacy", "veterinary", "arts_centre", "casino", "cinema", "community_centre", "conference_centre", "events_venue", "music_venue", "theatre", "post_office", "internet_cafe", "marketplace", "place_of_worship"],
        "building": ["commercial", "supermarket", "religious", "cathedral", "chapel", "church", "mosque", "shrine", "synagogue", "temple", "museum", "train_station", "sports_hall", "sports_centre", "stadium", "castle"],
        "craft": ["bakery", "brewery", "confectionery", "dressmaker", "embroiderer", "electronics_repair", "handicraft", "jeweller", "photographer", "pottery", "tailor"],
        "healthcare": ["audiologist", "counselling", "nurse", "optometrist", "physiotherapist", "podiatrist"], 
        "leisure": ["amusement_arcade", "dance", "dog_park", "fitness_centre", "ice_rink", "miniature_golf", "park", "pitch", "playground", "swimming_pool", "track", "water_park"],
        "shop": ["alcohol", "beverages", "butcher", "cheese", "chocolate", "coffee", "confectionery", "convenience", "deli", "food", "greengrocer", "health_food", "nuts", "pasta", "pastry", "seafood", "department_store", "general", "mall", "supermarket", "clothes", "fashion_accessories", "jewelry", "beauty", "cosmetics", "hairdresser", "massage", "optician", "electronics", "toys"],
        "tourism": ["attraction", "gallery", "museum", "theme_park", "zoo", "viewpoint"]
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

addresses = [
    "1850 E 115th St, Cleveland, OH",
    "12000 Euclid Ave, Cleveland, OH" ,
    "12301 Fairview Ct, Cleveland, OH", 
    "2208 Murray Hill Rd, Cleveland, OH",
    "18464 Lake Shore Blvd, Cleveland, OH",
    "201 Superior Ave, Cleveland, OH",
    "3686 West Boulevard, Cleveland, OH",
    "3131 West Boulevard, Cleveland, OH",
    "2029 West Boulevard, Cleveland, OH",
    "Euclid Ave, Cleveland, OH"
]

distance_weights = {
    "bar": {10: 5, 20: 3},
    "biergarten": {10: 5, 20: 3},
    "cafe": {5: 8, 10: 5, 20: 3},
    "fast_food":  {10: 5, 20: 3,},
    "food_court":  {10: 3, 20: 1},
    "ice_cream":  {5: 5, 10: 3, 20: 1},
    "pub": {10: 5, 20: 3},
    "restaurant":   {5: 8, 10: 6, 20: 4},
    "college":   {20: 1},
    "kindergarten":   {10: 3},
    "language_school": {20: 1},
    "library":  {10: 4, 20: 1},
    "dancing_school":  {20: 1},
    "research_institute":  {20: 1},
    "music_school":  {20: 1},
    "school":  {5: 8, 10: 5, 20: 2},
    "university":  {20: 1},
    "ferry_terminal":  {10: 1},
    "bus_station":  {3: 1},
    "atm":  {5: 1},
    "bank":  {5: 5, 10: 3, 20: 1},
    "clinic":  {20: 2},
    "dentist":  {20: 2},
    "doctors":  {20: 2},
    "hospital":  {20: 2},
    "pharmacy":  {10: 3, 20: 2},
    "veterinary":  {20: 0.5},
    "arts_centre":  {20: 1},
    "casino":  {20: 0.5},
    "cinema":  {20: 1},
    "community_centre":  {20: 0.5},
    "conference_centre":  {20: 0.5},
    "events_venue":  {20: 0.5},
    "music_venue":  {20: 1},
    "theatre":  {20: 1},
    "post_office":  {20: 1},
    "internet_cafe":  {20: 1},
    "marketplace":  {20: 2},
    "place_of_worship":  {20: 2},
    "commercial":  {20: 2},
    "supermarket":  {5: 10, 10: 8, 15: 5, 20: 2},
    "religious":  {20: 1},
    "cathedral":  {20: 1},
    "chapel":  {20: 1},
    "church":  {20: 1},
    "mosque":  {20: 1},
    "shrine":  {20: 1},
    "synagogue":  {20: 1},
    "temple":  {20: 1},
    "museum":  {20: 2},
    "train_station":  {5: 7, 10: 4, 15: 2, 20: 1},
    "sports_hall":  {20: 1},
    "sports_centre":  {20: 1},
    "stadium":  {20: 1},
    "castle":  {20: 0.1},
    "bakery":  {5: 6, 10: 4, 20: 2},
    "brewery":  {20: 1},
    "confectionery":  {20: 1},
    "dressmaker":  {20: 0.5},
    "embroiderer":  {20: 1},
    "electronics_repair":  {20: 1},
    "handicraft":  {20: 0.5},
    "jeweller":  {20: 1},
    "photographer":  {20: 1},
    "pottery":  {20: 1},
    "tailor":  {20: 1}, 
    "audiologist": {20: 1}, 
    "counselling": {20: 1}, 
    "nurse": {20: 1}, 
    "optometrist": {20: 1}, 
    "physiotherapist": {20: 1}, 
    "podiatrist": {20: 1}, 
    "amusement_arcade": {20: 1}, 
    "dance": {20: 1}, 
    "dog_park": {20: 1}, 
    "fitness_centre": {20: 1}, 
    "ice_rink": {20: 1}, 
    "miniature_golf": {20: 1}, 
    "park": {20: 1}, 
    "pitch": {20: 1}, 
    "playground": {20: 1}, 
    "swimming_pool": {20: 1}, 
    "track": {20: 1}, 
    "water_park": {20: 1}, 
    "alcohol": {10: 1}, 
    "beverages": {10: 1}, 
    "butcher": {10: 1}, 
    "cheese": {10: 0.5}, 
    "chocolate": {10: 0.5}, 
    "coffee": {15: 1, 5: 2}, 
    "confectionery": {10: 1}, 
    "convenience": {5: 6, 10: 4, 15: 2, 20: 1}, 
    "deli": {5: 5, 10: 3, 20: 1}, 
    "food": {10: 6, 20: 3}, 
    "greengrocer": {5: 5, 10: 2, 20: 1}, 
    "health_food": {20: 1}, 
    "nuts": {10: 1}, 
    "pasta": {10: 1}, 
    "pastry": {20: 1}, 
    "seafood": {10: 1}, 
    "department_store": {5: 8, 10: 4, 15: 2, 20: 1}, 
    "general": {5: 6, 10: 4, 15: 2, 20: 1}, 
    "mall": {5: 8, 10: 4, 15: 2, 20: 1}, 
    "supermarket": {5: 10, 10: 8, 15: 4, 20: 2}, 
    "clothes": {5: 4, 10: 3, 15: 1, 20: 1}, 
    "fashion_accessories": {20: 1}, 
    "jewelry": {20: 1}, 
    "beauty": {20: 1}, 
    "cosmetics": {20: 1}, 
    "hairdresser": {10: 4, 20: 1}, 
    "massage": {20: 1}, 
    "optician": {20: 1}, 
    "electronics": {20: 1}, 
    "toys": {20: 1},
    "attraction": {20: 1}, 
    "gallery": {20: 1}, 
    "museum": {20: 1}, 
    "theme_park": {20: 1}, 
    "zoo": {20: 1},
    "viewpoint": {20: 1}
}

df_scores = walk_scores(all_coords, place="Cleveland, Ohio, USA", minutes=20, distance_weights=distance_weights)
df_scores.to_csv("final_walk_scores.csv")