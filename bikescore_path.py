
import pandas as pd
pd.set_option('display.max_columns', None)

# Import the metrics functions
from metrics import *


def bike_score_tracts(origin, destination,preference):
    #Preference : refers the preferred route
    # length = shortest route
    # travel_time = quickest route

    # Get the optimal route
    route, route_gpd = directions(origin, destination, preference)

    # Download the Cleveland raster
    dem_file = '/Users/chelseazebaze/PycharmProjects/PythonProject/cleveland_dem.tif'

    # Determine the metric scores
    metric_scores = {"bike_lane_density" : bike_lane_density(route, route_gpd),
                   "intersection_density" : intersection_density(route, route_gpd),
                   "percent_biking" : percent_biking(origin),
                    "mobility_hub" : mobility_hub(origin),
                    "rental_bikes" : rental_bike(origin),
                   "amenities" : amenity_score(origin),
                   "slope" : slope(route_gpd, dem_file)}

    weights = {"bike_lane_density" : 0.25,
                   "intersection_density" : 0.18,
                   "percent_biking" : 0.15,
                    "mobility_hub" : 0.08,
                    "rental_bikes" : 0.08,
                   "amenities" : 0.18,
                   "slope" : 0.08
                   }

    # Calculate the bike score
    bike_score = sum(metric_scores[k] * weights[k] for k in metric_scores)
    return bike_score




bike_scores = bike_score_tracts("Kelvin Smith Library", "Sears Library", "travel_time")
print(bike_scores)
