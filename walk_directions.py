import osmnx as ox
G = ox.graph_from_place("Cleveland, Ohio, USA", network_type="walk")

G = ox.routing.add_edge_speeds(G)
G = ox.routing.add_edge_travel_times(G)

# get the nearest network nodes to two lat/lng points with the distance module
orig = ox.distance.nearest_nodes(G, X=-81.81134390465288, Y=41.71118729596356)
dest = ox.distance.nearest_nodes(G, X=-81.60614066457657, Y=41.501982192050335)


# find the shortest path between nodes, minimizing travel time, then plot it
route = ox.routing.shortest_path(G, orig, dest, weight="travel_time")
fig, ax = ox.plot.plot_graph_route(G, route, node_size=0)

#Route gives the IDs to turn at, not sure on the useful-ness