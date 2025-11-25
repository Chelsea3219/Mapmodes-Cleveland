#Prepare the Environment
import geopandas as gpd
import pandas as pd
from cligj import normalize_feature_inputs
from shapely.geometry import Point
pd.set_option('display.max_columns', None)
import osmnx as ox
import numpy as np


# Fix the Certification issue
import ssl
import certifi
import urllib.request
ssl_context = ssl.create_default_context(cafile=certifi.where()) # Create SSL context using certifi
import json


def bike_score_tracts(address):
    # Change the address to coordinates
    lat, lon = ox.geocode(address)
    point = Point(lon, lat) # Determine which census tracts the address is in
    point_gpf = gpd.GeoDataFrame([{'geometry': point}], crs="EPSG:4326")



    # Import the census tracts
    path1 = '/Users/chelseazebaze/PycharmProjects/PythonProject/Tracts.geojson'
    tracts = gpd.read_file(path1)



    # Import the amenities
    path2 = '/Users/chelseazebaze/PycharmProjects/PythonProject/amenities.geojson'
    amenities = gpd.read_file(path2)

    # Re-project the CRS (meters)
    point_gpf = point_gpf.to_crs(epsg=3857)  # Your address
    amenities = amenities.to_crs(epsg=3857)
    tracts = tracts.to_crs(epsg=3857)

    # Assign the address to a census tracts
    joined_tracts = gpd.sjoin(point_gpf, tracts, how = 'left', predicate='within')

    # Determine the closet amenities
    amenities['distance_m'] = amenities.geometry.distance(point_gpf.geometry.iloc[0])
    nearest_amenities = amenities[amenities['distance_m'] < 8000]

    # Uses Inverse Distance Decay to re-weighed the amenities based on distance
    amenities_weights = nearest_amenities['weights'] * np.exp(-0.002 * nearest_amenities['distance_m']).to_numpy()
    amenity_score = amenities_weights.sum() / len(nearest_amenities) # normalized amenity score



    # Proximity to mobility hubs
    url1 = 'https://services3.arcgis.com/dty2kHktVXHrqO8i/arcgis/rest/services/Cleveland_and_Cuyahoga_County_Shared_Mobility_Hubs/FeatureServer/0/query?outFields=*&where=1%3D1&f=geojson'
    response = urllib.request.urlopen(url1, context=ssl_context)
    text = response.read().decode("utf-8")
    hubs = gpd.GeoDataFrame.from_features(json.loads(text), crs="EPSG:3857")
    hubs['distance_m'] = hubs.geometry.distance(point)
    nearest_hubs = hubs[hubs['distance_m'] < 8000]
    hub_weights = 5 * np.exp(-0.002 * nearest_hubs['distance_m']) # Inverse Distance Decay
    hub_score = hub_weights.sum() / (5*len(nearest_hubs))



    # Proximity to rental bike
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



    # Bike Score
    # Ranking : available_bikes and slope = 1, bike_lane_density and intersection_density = 2, amenities and hubs = 3, %Bing = 4
    bike_score = (0.15*joined_tracts['%Biking'] + 0.25*joined_tracts['bike_lane_density'] + 0.18*joined_tracts['intersection_density']
                  +0.08*joined_tracts['slope'] + 0.18*amenity_score + 0.08*available_bike_score + 0.08*hub_score)
    #print(joined_tracts, amenity_score, available_bike_score, hub_score)
    return round(bike_score*100)


address = 'Kelvin Smith Library'
a = bike_score_tracts(address)
print(a)