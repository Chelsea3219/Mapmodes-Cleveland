# Prepare the environment
import geopandas as gpd
import osmnx as ox
import networkx as nx
from shapely.geometry import Point, LineString
import numpy as np
from rasterstats import zonal_stats
import rasterio

# Fix the Certification issue
import ssl
import certifi
import urllib.request

from CensusTracts import street_length

ssl_context = ssl.create_default_context(cafile=certifi.where()) # Create SSL context using certifi
import json


# Determine the optimal route
def directions(origin, destination, preference):
    #Preference : refers the preferred route
    # length = shortest route
    # travel_time = quickest route

    # Change the addresses to coordinates
    lat1, lon1 = ox.geocode(origin)
    lat2, lon2 = ox.geocode(destination)

    # Import information about Cleveland using osmnx api
    place = 'Cleveland, Ohio, USA'
    G = ox.graph_from_place(place, network_type='bike')

    # Find the nearest node from origin and destination
    origin_node = ox.distance.nearest_nodes(G, lon1, lat1)
    destination_node = ox.distance.nearest_nodes(G, lon2, lat2)

    # Find the optimal route
    G = ox.add_edge_speeds(G)
    G = ox.add_edge_travel_times(G)

    # Find the route
    route = nx.shortest_path(G, source=origin_node, target=destination_node, weight=preference)

    # Convert the route into a geo dataframe
    route_gpd = ox.routing.route_to_gdf(G, route)[['geometry', 'length']]

    return route, route_gpd

# Determine the bike_lane density
def bike_lane_density(route, route_gpd):
    path1 = '/Users/chelseazebaze/PycharmProjects/PythonProject/bike_network_df.geojson'
    bike_network_df = gpd.read_file(path1)
    bike_network_df = bike_network_df.to_crs(route_gpd.crs)
    joined1 = gpd.sjoin(bike_network_df, route_gpd, how='inner', predicate='intersects')
    bike_lane_density = joined1['length_right'].sum() / route_gpd['length'].sum()

    return bike_lane_density

# Determine the intersection density
def intersection_density(route, route_gpd):
    # Determine the number of intersections
    G = ox.graph_from_place("Cleveland, Ohio, USA", network_type='bike')
    degrees = dict(G.degree())
    intersection_ct = sum(1 for i in route if degrees[i] >= 3)

    # Determine the intersection density
    total_length = route_gpd['length'].sum()
    intersection_density = intersection_ct / total_length

    return intersection_density

# Determine the percent biking
def percent_biking(origin):
    # Convert origin to coordinates
    lat1, lon1 = ox.geocode(origin)

    # Convert to a GeoDataFrame (Note: Point(lon, lat))
    point_gdf = gpd.GeoDataFrame( {'origin': [origin]}, geometry=[Point(lon1, lat1)], crs="EPSG:4326")

    # Determine the percent_biking score
    tracts_df = gpd.read_file('/Users/chelseazebaze/PycharmProjects/PythonProject/Tracts.geojson')
    tracts_df = tracts_df.to_crs(point_gdf.crs)
    joined = gpd.sjoin(point_gdf, tracts_df, how="left", predicate="within")

    # Determine the percent biking score
    percent_biking = joined['%Biking']
    return percent_biking

# Determines the proximity to mobility hubs
def mobility_hub(origin):
    # Converts the origin to coordinates
    lat1, lon1 = ox.geocode(origin)
    point = Point(lon1, lat1)

    # Link to Mobility Hub API
    url1 = 'https://services3.arcgis.com/dty2kHktVXHrqO8i/arcgis/rest/services/Cleveland_and_Cuyahoga_County_Shared_Mobility_Hubs/FeatureServer/0/query?outFields=*&where=1%3D1&f=geojson'
    response = urllib.request.urlopen(url1, context=ssl_context)
    text = response.read().decode("utf-8")
    hubs = gpd.GeoDataFrame.from_features(json.loads(text), crs="EPSG:3857")
    hubs['distance_m'] = hubs.geometry.distance(point)

    nearest_hubs = hubs[hubs['distance_m'] < 8000]
    hub_weights = 5 * np.exp(-0.002 * nearest_hubs['distance_m']) # Inverse Distance Decay
    hub_score = hub_weights.sum() / (5*len(nearest_hubs))

    return hub_score

# Determine the rental bike score
def rental_bike(origin):
    lat1, lon1 = ox.geocode(origin)
    point = Point(lon1, lat1)

    # Import the available data from the GBFS API
    url2 = 'https://mds.bird.co/gbfs/v2/public/cleveland/free_bike_status.json'
    respone = urllib.request.urlopen(url2, context=ssl_context)
    text = respone.read().decode("utf-8")
    data = json.loads(text)
    bike_list = data['data']['bikes']
    bikes = gpd.GeoDataFrame(bike_list,
                             geometry = [Point( i['lon'], i['lat']) for i in bike_list],
                            crs="EPSG:3857")
    bikes['distance_m'] = bikes.geometry.distance(point)
    available_bike = bikes[(bikes['distance_m'] < 500) &
                           (bikes['is_reserved'] == False) &
                           (bikes['is_disabled'] == False) &
                           (bikes['current_fuel_percent']) > 0.50]
    bike_weights = np.exp(-0.001 * available_bike['distance_m'])
    available_bike_score = bike_weights.sum() / len(available_bike)

    return available_bike_score

# Determine the amenity score
def amenity_score(origin):
    lat1, lon1 = ox.geocode(origin)
    point_gdf = gpd.GeoDataFrame( {'origin': [origin]}, geometry=[Point(lon1, lat1)], crs="EPSG:4326")
    point_gdf = point_gdf.to_crs(epsg=3857)

    # Import the amenities
    amenities = gpd.read_file('/Users/chelseazebaze/PycharmProjects/PythonProject/amenities.geojson')

    # Re-project the CRS (meters)
    amenities = amenities.to_crs(point_gdf.crs)

    # Determine the closet amenities
    amenities['distance_m'] = amenities.geometry.distance(point_gdf.geometry.iloc[0])
    nearest_amenities = amenities[amenities['distance_m'] < 8000]

    # Uses Inverse Distance Decay to re-weighed the amenities based on distance
    amenities_weights = nearest_amenities['weights'] * np.exp(-0.002 * nearest_amenities['distance_m'])
    amenity_score = amenities_weights.sum() / len(nearest_amenities) # normalized amenity score

    return amenity_score


# Determine the slope score
def slope(route_gpd, dem_file):
    # Checks the crs of the cleveland dem file
    with rasterio.open(dem_file) as src:
        dem_crs = src.crs
    # Reproject route to DEM CRS
    route_dem = route_gpd.to_crs(dem_crs)

    # Computes the min, max, and avg of the street-street connection
    stats = zonal_stats(route_gpd, dem_file, stats=['min', 'max'], all_touched=True)

    # Rise in elevation, Street Lengths, and Slopes
    diff_elevation = np.array([ (i["max"] - i["min"]) for i in stats])
    route_m= route_gpd.to_crs(32617)  # UTM for Cleveland
    street_length = route_m.geometry.length.to_numpy()
    slope = diff_elevation / street_length

    # Determines the average slope of the route
    avg_slope = np.sum(slope*street_length) / street_length.sum()

    return avg_slope


