import requests
import json
import folium
import pandas as pd
import webbrowser
import os
import tempfile

# Your Transitland API key
api_key = "msh7X9vx36vb7VGumVMJAZS7GtY1XnM9"

# The correct Onestop ID for Greater Cleveland RTA's GTFS Realtime feed
feed_key = "f-greaterclevelandregionaltransitauthority~rt"

# The API endpoint for vehicle positions
url = f"https://transit.land/api/v2/rest/feeds/{feed_key}/download_latest_rt/vehicle_positions.json"

# Set up the headers for authentication
headers = {
    "apikey": api_key
}


# Make the GET request to the API
try:
    response = requests.get(url, headers=headers)
    response.raise_for_status()  # Raise an exception for bad status codes

    # Parse the JSON response
    data = response.json()

    print(data)

    vehicles_list = []

    # Optional: Extract and print specific information for each vehicle
    if "entity" in data:
        for entity in data["entity"]:
            if "vehicle" in entity and "position" in entity["vehicle"]:
                vehicle = entity["vehicle"]
                position = vehicle["position"]
                    
                vehicle_id = vehicle.get("vehicle", {}).get("id", "N/A")
                trip_id = vehicle.get("trip", {}).get("trip_id", "N/A")
                latitude = position.get('latitude')
                longitude = position.get('longitude')

                vehicles_list.append({
                        "vehicle_id": vehicle_id,
                        "trip_id": trip_id,
                        "latitude": latitude,
                        "longitude": longitude
                    })

            # Create a pandas DataFrame from the list of dictionaries
            df = pd.DataFrame(vehicles_list)

except requests.exceptions.RequestException as e:
    print(f"Error making API request: {e}")
except json.JSONDecodeError as e:
    print(f"Error decoding JSON response: {e}")


center_lat = df['latitude'].mean()
center_lon = df['longitude'].mean()
m = folium.Map(location=[center_lat, center_lon], zoom_start=12)

    # Plot each vehicle marker from the DataFrame
for index, row in df.iterrows():
    popup_text = f"<b>Vehicle ID:</b> {row['vehicle_id']}<br><b>Trip ID:</b> {row['trip_id']}"
    folium.Marker(
        location=[row['latitude'], row['longitude']],
        popup=popup_text,
        icon=folium.Icon(color="blue", icon="bus", prefix="fa")
    ).add_to(m)

    # Add a title and save the map to an HTML file
title_html = '<h3 align="center" style="font-size:20px"><b>Live Cleveland RTA Vehicles</b></h3>'
m.get_root().html.add_child(folium.Element(title_html))


temp_file = tempfile.NamedTemporaryFile(suffix=".html", delete=False)
m.save(temp_file.name)

# Open the temporary file in the default web browser
webbrowser.open_new_tab(temp_file.name)


