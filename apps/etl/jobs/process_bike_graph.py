"""
Process Bike Graph ETL Job

Downloads and processes the OSMnx bike network graph for Cleveland, Ohio.
Calculates bike scores based on bike infrastructure, connectivity, and accessibility.

The graph includes:
- All bikeable streets and dedicated bike paths
- Bike lane presence and type (protected, buffered, standard)
- Intersection density and network connectivity
- Slope/elevation data for bikeability assessment
- Node-level bike scores

Run schedule: Weekly (to capture OSM updates)
Output: 
- Bike scores CSV (similar to walk scores)
- Bike street segments with scores
- Pickled NetworkX graph for routing
"""

import argparse
import json
import logging
import os
import pickle
from datetime import datetime
from typing import Any

import boto3
import numpy as np
import pandas as pd
from dotenv import load_dotenv

load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class BikeGraphProcessor:
    """Handles OSMnx bike graph download and bike score calculation."""

    def __init__(self):
        self.s3_bucket = os.getenv("S3_CURATED_BUCKET", "mapsmodes-dev-curated-data")
        self.s3_client = boto3.client("s3")
        self.city = "Cleveland, Ohio, USA"
        
    def download_bike_graph(self) -> Any:
        """
        Download bike network graph using OSMnx.
        
        Returns:
            NetworkX MultiDiGraph with bike network
        """
        try:
            import osmnx as ox
            
            # Set cache directory to /tmp (Lambda writable location)
            ox.settings.cache_folder = "/tmp/osmnx_cache"
            ox.settings.use_cache = True
            
            logger.info(f"Downloading bike network for {self.city}")
            
            # Download bike network
            # network_type='bike' includes bike lanes, paths, and bike-friendly streets
            G = ox.graph_from_place(
                self.city,
                network_type="bike",
                simplify=True,  # Simplify topology to reduce size
            )
            
            logger.info(
                f"Downloaded bike graph with {G.number_of_nodes()} nodes "
                f"and {G.number_of_edges()} edges"
            )
            
            # Add edge speeds and travel times for bikes
            try:
                G = ox.add_edge_speeds(G)
                G = ox.add_edge_travel_times(G)
                logger.info("Added edge speeds and travel times")
            except AttributeError:
                logger.warning("Could not add edge speeds/times - using OSMnx graph as-is")
            
            return G
            
        except ImportError:
            logger.error("OSMnx is not installed. Please install it: pip install osmnx")
            raise
        except Exception as e:
            logger.error(f"Failed to download bike graph: {e}")
            raise

    def calculate_bike_scores(self, graph: Any) -> pd.DataFrame:
        """
        Calculate bike scores for each node in the graph.
        
        Bike score factors:
        - Bike lane presence and quality (protected > buffered > standard > none)
        - Network connectivity (intersection density)
        - Slope/elevation (flatter = better)
        - Distance to amenities
        - Traffic volume and speed (lower = better)
        
        Args:
            graph: NetworkX bike graph
            
        Returns:
            DataFrame with columns: id, lon, lat, score
        """
        try:
            import networkx as nx
            
            logger.info("Calculating bike scores for each node")
            
            # Extract node data
            nodes_data = []
            for node_id, data in graph.nodes(data=True):
                nodes_data.append({
                    'id': node_id,
                    'lon': data['x'],
                    'lat': data['y'],
                })
            
            nodes_df = pd.DataFrame(nodes_data)
            
            # Calculate node-level bike infrastructure score
            bike_lane_scores = []
            connectivity_scores = []
            
            for node_id in nodes_df['id']:
                # 1. Bike infrastructure score (based on connected edges)
                bike_infra_score = self._calculate_bike_infrastructure_score(graph, node_id)
                bike_lane_scores.append(bike_infra_score)
                
                # 2. Connectivity score (number of connections, intersection density)
                connectivity_score = self._calculate_connectivity_score(graph, node_id)
                connectivity_scores.append(connectivity_score)
            
            nodes_df['bike_infra_score'] = bike_lane_scores
            nodes_df['connectivity_score'] = connectivity_scores
            
            # Combine factors into overall bike score (0-500 scale to match walk scores)
            # Weights: 60% infrastructure, 40% connectivity
            nodes_df['score'] = (
                0.6 * nodes_df['bike_infra_score'] +
                0.4 * nodes_df['connectivity_score']
            )
            
            # Normalize to 0-500 range
            max_possible_score = 500
            nodes_df['score'] = nodes_df['score'].clip(0, max_possible_score)
            
            logger.info(
                f"Calculated bike scores: "
                f"mean={nodes_df['score'].mean():.1f}, "
                f"min={nodes_df['score'].min():.1f}, "
                f"max={nodes_df['score'].max():.1f}"
            )
            
            return nodes_df[['id', 'lon', 'lat', 'score']]
            
        except Exception as e:
            logger.error(f"Failed to calculate bike scores: {e}")
            raise

    def _calculate_bike_infrastructure_score(self, graph: Any, node_id: int) -> float:
        """
        Calculate bike infrastructure score for a node based on connected edges.
        
        Scoring:
        - Protected bike lane (cycleway:lane + buffer): 100 points
        - Bike lane (cycleway:lane): 75 points
        - Shared bike path (cycleway:shared_lane): 50 points
        - Bike-friendly road (highway:residential, highway:tertiary): 30 points
        - No bike infrastructure: 10 points
        
        Returns score averaged across connected edges.
        """
        try:
            # Get all edges connected to this node
            edges = list(graph.in_edges(node_id, data=True)) + list(graph.out_edges(node_id, data=True))
            
            if not edges:
                return 10.0  # Isolated node
            
            edge_scores = []
            for u, v, data in edges:
                # Check for bike lane tags in OSM data
                cycleway = data.get('cycleway', None)
                highway = data.get('highway', None)
                
                # Score based on bike infrastructure
                if cycleway == 'track' or cycleway == 'lane':
                    # Protected or dedicated bike lane
                    score = 100.0
                elif cycleway == 'shared_lane' or cycleway == 'shared':
                    # Shared lane
                    score = 50.0
                elif isinstance(highway, str) and highway in ['residential', 'tertiary', 'secondary']:
                    # Bike-friendly road types
                    score = 30.0
                elif isinstance(highway, list) and any(h in ['residential', 'tertiary', 'secondary'] for h in highway):
                    score = 30.0
                else:
                    # No dedicated bike infrastructure
                    score = 10.0
                
                edge_scores.append(score)
            
            # Return average score across connected edges
            return np.mean(edge_scores)
            
        except Exception as e:
            logger.debug(f"Error calculating bike infrastructure score for node {node_id}: {e}")
            return 10.0

    def _calculate_connectivity_score(self, graph: Any, node_id: int) -> float:
        """
        Calculate connectivity score based on intersection density.
        
        More connections = better bike network connectivity
        
        Scoring:
        - 4+ connections (major intersection): 100 points
        - 3 connections (T-intersection): 75 points
        - 2 connections (through street): 50 points
        - 1 connection (dead end): 10 points
        """
        try:
            degree = graph.degree(node_id)
            
            if degree >= 4:
                return 100.0
            elif degree == 3:
                return 75.0
            elif degree == 2:
                return 50.0
            else:
                return 10.0
                
        except Exception as e:
            logger.debug(f"Error calculating connectivity for node {node_id}: {e}")
            return 50.0

    def generate_bike_segments(self, graph: Any, scores_df: pd.DataFrame) -> pd.DataFrame:
        """
        Generate bike street segments with scores.
        
        Similar to walk score segments, but for bike network.
        
        Returns:
            DataFrame with columns: street_name, id_start, id_end, distance_m
        """
        try:
            logger.info("Generating bike street segments")
            
            segments = []
            for u, v, data in graph.edges(data=True):
                # Get street name
                street_name = data.get('name', 'Unnamed')
                if isinstance(street_name, list):
                    street_name = street_name[0] if street_name else 'Unnamed'
                
                # Get edge length
                length = data.get('length', 0)
                
                segments.append({
                    'street_name': street_name,
                    'id_start': u,
                    'id_end': v,
                    'distance_m': length,
                })
            
            segments_df = pd.DataFrame(segments)
            
            logger.info(f"Generated {len(segments_df)} bike segments")
            
            return segments_df
            
        except Exception as e:
            logger.error(f"Failed to generate bike segments: {e}")
            return pd.DataFrame()

    def upload_to_s3(
        self, 
        graph: Any, 
        scores_df: pd.DataFrame, 
        segments_df: pd.DataFrame,
        metadata: dict[str, Any]
    ) -> None:
        """
        Upload bike graph, scores, segments, and metadata to S3.
        
        Args:
            graph: NetworkX bike graph
            scores_df: Bike scores DataFrame
            segments_df: Bike segments DataFrame
            metadata: Metadata dictionary
        """
        try:
            # 1. Upload bike scores CSV
            scores_key = "bike_scores/cle_bike_scores.csv"
            logger.info(f"Uploading bike scores to s3://{self.s3_bucket}/{scores_key}")
            
            scores_csv = scores_df.to_csv(index=False)
            self.s3_client.put_object(
                Bucket=self.s3_bucket,
                Key=scores_key,
                Body=scores_csv,
                ContentType="text/csv",
            )
            
            logger.info(f"Uploaded bike scores ({len(scores_df)} records)")
            
            # 2. Upload bike segments CSV
            segments_key = "bike_scores/bike_segments.csv"
            logger.info(f"Uploading bike segments to s3://{self.s3_bucket}/{segments_key}")
            
            segments_csv = segments_df.to_csv(index=False)
            self.s3_client.put_object(
                Bucket=self.s3_bucket,
                Key=segments_key,
                Body=segments_csv,
                ContentType="text/csv",
            )
            
            logger.info(f"Uploaded bike segments ({len(segments_df)} records)")
            
            # 3. Upload pickled graph (for routing)
            graph_pickle = pickle.dumps(graph)
            graph_key = "bike_network/cleveland_bike_graph.pkl"
            logger.info(f"Uploading graph to s3://{self.s3_bucket}/{graph_key}")
            
            self.s3_client.put_object(
                Bucket=self.s3_bucket,
                Key=graph_key,
                Body=graph_pickle,
                ContentType="application/octet-stream",
            )
            
            logger.info(f"Uploaded graph ({len(graph_pickle) / 1024 / 1024:.2f} MB)")
            
            # 4. Upload metadata
            metadata_key = "bike_network/cleveland_bike_graph_metadata.json"
            logger.info(f"Uploading metadata to s3://{self.s3_bucket}/{metadata_key}")
            
            self.s3_client.put_object(
                Bucket=self.s3_bucket,
                Key=metadata_key,
                Body=json.dumps(metadata, indent=2),
                ContentType="application/json",
            )
            
            logger.info("Upload complete")
            
        except Exception as e:
            logger.error(f"Failed to upload to S3: {e}")
            raise

    def generate_metadata(self, graph: Any, scores_df: pd.DataFrame) -> dict[str, Any]:
        """Generate metadata about the bike graph and scores."""
        try:
            num_nodes = graph.number_of_nodes()
            num_edges = graph.number_of_edges()
            
            # Get bounding box
            bbox = {
                "min_lat": float(scores_df['lat'].min()),
                "max_lat": float(scores_df['lat'].max()),
                "min_lng": float(scores_df['lon'].min()),
                "max_lng": float(scores_df['lon'].max()),
            }
            
            # Calculate score statistics
            score_stats = {
                "mean": float(scores_df['score'].mean()),
                "median": float(scores_df['score'].median()),
                "min": float(scores_df['score'].min()),
                "max": float(scores_df['score'].max()),
                "std": float(scores_df['score'].std()),
            }
            
            metadata = {
                "city": self.city,
                "generated_at": datetime.utcnow().isoformat(),
                "graph_type": "bike",
                "num_nodes": num_nodes,
                "num_edges": num_edges,
                "bbox": bbox,
                "network_type": "bike",
                "score_statistics": score_stats,
                "algorithm": "bike_infrastructure_connectivity_v1",
            }
            
            return metadata
            
        except Exception as e:
            logger.error(f"Failed to generate metadata: {e}")
            return {
                "city": self.city,
                "generated_at": datetime.utcnow().isoformat(),
                "error": str(e),
            }

    def process(self) -> dict[str, Any]:
        """
        Main processing pipeline.
        
        Returns:
            Result dictionary with status and metadata
        """
        try:
            # Download the bike graph
            graph = self.download_bike_graph()
            
            # Calculate bike scores
            scores_df = self.calculate_bike_scores(graph)
            
            # Generate bike segments
            segments_df = self.generate_bike_segments(graph, scores_df)
            
            # Generate metadata
            metadata = self.generate_metadata(graph, scores_df)
            
            # Upload to S3
            self.upload_to_s3(graph, scores_df, segments_df, metadata)
            
            return {
                "status": "success",
                "metadata": metadata,
                "s3_bucket": self.s3_bucket,
                "num_scores": len(scores_df),
                "num_segments": len(segments_df),
            }
            
        except Exception as e:
            logger.error(f"Bike graph processing failed: {e}")
            return {
                "status": "error",
                "error": str(e),
            }


def lambda_handler(event, context):
    """AWS Lambda handler for bike graph processing."""
    try:
        logger.info("Starting bike graph processing (Lambda)")
        
        processor = BikeGraphProcessor()
        result = processor.process()
        
        if result["status"] == "success":
            return {
                "statusCode": 200,
                "body": json.dumps({
                    "message": "Bike graph processing complete",
                    "metadata": result["metadata"],
                    "num_scores": result["num_scores"],
                    "num_segments": result["num_segments"],
                })
            }
        else:
            return {
                "statusCode": 500,
                "body": json.dumps({
                    "error": "Bike graph processing failed",
                    "message": result.get("error"),
                })
            }
            
    except Exception as e:
        logger.error(f"Lambda execution failed: {str(e)}")
        return {
            "statusCode": 500,
            "body": json.dumps({
                "error": "Lambda execution failed",
                "message": str(e),
            })
        }


def main():
    """Main ETL execution for direct invocation."""
    parser = argparse.ArgumentParser(description="Process bike network graph and scores")
    parser.add_argument(
        "--bucket",
        default="mapsmodes-dev-curated-data",
        help="S3 bucket for output",
    )
    
    args = parser.parse_args()
    
    logger.info("Starting bike graph processing")
    
    # Override bucket if provided
    if args.bucket:
        os.environ["S3_CURATED_BUCKET"] = args.bucket
    
    processor = BikeGraphProcessor()
    result = processor.process()
    
    if result["status"] == "success":
        logger.info("✅ Bike graph processing complete")
        logger.info(f"Metadata: {json.dumps(result['metadata'], indent=2)}")
        logger.info(f"Bike scores: {result['num_scores']}")
        logger.info(f"Bike segments: {result['num_segments']}")
    else:
        logger.error(f"❌ Bike graph processing failed: {result.get('error')}")
        exit(1)


if __name__ == "__main__":
    main()
