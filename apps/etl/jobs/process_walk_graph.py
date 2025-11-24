"""
Process Walk Graph ETL Job

Downloads and caches the OSMnx walking network graph for Cleveland, Ohio.
This pre-computed graph is used by the navigation API to calculate walking routes.

The graph includes:
- All walkable streets and paths in Cleveland
- Edge weights for travel time calculations
- Street names and network topology
- Node coordinates for routing

Run schedule: Weekly (to capture OSM updates)
Output: Pickled NetworkX graph + metadata JSON stored in S3
"""

import argparse
import json
import logging
import os
import pickle
from datetime import datetime
from typing import Any

import boto3
from dotenv import load_dotenv

load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class WalkGraphProcessor:
    """Handles OSMnx walk graph download and caching."""

    def __init__(self):
        self.s3_bucket = os.getenv("S3_CURATED_BUCKET", "mapsmodes-dev-curated-data")
        self.s3_client = boto3.client("s3")
        self.city = "Cleveland, Ohio, USA"
        
    def download_walk_graph(self) -> Any:
        """
        Download walking network graph using OSMnx.
        
        Returns:
            NetworkX MultiDiGraph with walk network
        """
        try:
            import osmnx as ox
            
            # Set cache directory to /tmp (Lambda writable location)
            ox.settings.cache_folder = "/tmp/osmnx_cache"
            ox.settings.use_cache = True
            
            logger.info(f"Downloading walk network for {self.city}")
            
            # Download walk network
            # network_type='walk' includes footpaths, sidewalks, and streets accessible by pedestrians
            G = ox.graph_from_place(
                self.city,
                network_type="walk",
                simplify=True,  # Simplify topology to reduce size
            )
            
            logger.info(
                f"Downloaded graph with {G.number_of_nodes()} nodes "
                f"and {G.number_of_edges()} edges"
            )
            
            # Add edge speeds and travel times
            # OSMnx 1.9.1 uses add_edge_speeds and add_edge_travel_times functions
            # These are top-level functions, not in ox.routing module
            try:
                G = ox.add_edge_speeds(G)
                G = ox.add_edge_travel_times(G)
                logger.info("Added edge speeds and travel times")
            except AttributeError:
                # Fallback for older OSMnx versions
                logger.warning("Could not add edge speeds/times - using OSMnx graph as-is")
            
            return G
            
        except ImportError:
            logger.error("OSMnx is not installed. Please install it: pip install osmnx")
            raise
        except Exception as e:
            logger.error(f"Failed to download walk graph: {e}")
            raise

    def generate_metadata(self, graph: Any) -> dict[str, Any]:
        """
        Generate metadata about the walk graph.
        
        Args:
            graph: NetworkX graph
            
        Returns:
            Metadata dictionary
        """
        try:
            import networkx as nx
            
            # Calculate basic graph statistics
            num_nodes = graph.number_of_nodes()
            num_edges = graph.number_of_edges()
            
            # Get bounding box
            nodes_data = [(data['y'], data['x']) for _, data in graph.nodes(data=True)]
            lats, lons = zip(*nodes_data)
            
            bbox = {
                "min_lat": min(lats),
                "max_lat": max(lats),
                "min_lng": min(lons),
                "max_lng": max(lons),
            }
            
            # Calculate some network metrics
            try:
                # These can be expensive for large graphs, so we catch errors
                avg_node_degree = sum(dict(graph.degree()).values()) / num_nodes
                
                metadata = {
                    "city": self.city,
                    "generated_at": datetime.utcnow().isoformat(),
                    "graph_type": "walk",
                    "num_nodes": num_nodes,
                    "num_edges": num_edges,
                    "bbox": bbox,
                    "avg_node_degree": round(avg_node_degree, 2),
                    "simplify": True,
                    "network_type": "walk",
                }
            except Exception as e:
                logger.warning(f"Could not calculate advanced metrics: {e}")
                metadata = {
                    "city": self.city,
                    "generated_at": datetime.utcnow().isoformat(),
                    "graph_type": "walk",
                    "num_nodes": num_nodes,
                    "num_edges": num_edges,
                    "bbox": bbox,
                    "network_type": "walk",
                }
            
            return metadata
            
        except Exception as e:
            logger.error(f"Failed to generate metadata: {e}")
            return {
                "city": self.city,
                "generated_at": datetime.utcnow().isoformat(),
                "error": str(e),
            }

    def upload_to_s3(self, graph: Any, metadata: dict[str, Any]) -> None:
        """
        Upload graph and metadata to S3.
        
        Args:
            graph: NetworkX graph to upload
            metadata: Metadata dictionary
        """
        try:
            # Pickle the graph
            graph_pickle = pickle.dumps(graph)
            
            # Upload graph
            graph_key = "walk_network/cleveland_walk_graph.pkl"
            logger.info(f"Uploading graph to s3://{self.s3_bucket}/{graph_key}")
            
            self.s3_client.put_object(
                Bucket=self.s3_bucket,
                Key=graph_key,
                Body=graph_pickle,
                ContentType="application/octet-stream",
            )
            
            logger.info(
                f"Uploaded graph ({len(graph_pickle) / 1024 / 1024:.2f} MB)"
            )
            
            # Upload metadata
            metadata_key = "walk_network/cleveland_walk_graph_metadata.json"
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

    def process(self) -> dict[str, Any]:
        """
        Main processing pipeline.
        
        Returns:
            Result dictionary with status and metadata
        """
        try:
            # Download the walk graph
            graph = self.download_walk_graph()
            
            # Generate metadata
            metadata = self.generate_metadata(graph)
            
            # Upload to S3
            self.upload_to_s3(graph, metadata)
            
            return {
                "status": "success",
                "metadata": metadata,
                "s3_bucket": self.s3_bucket,
                "s3_key": "walk_network/cleveland_walk_graph.pkl",
            }
            
        except Exception as e:
            logger.error(f"Walk graph processing failed: {e}")
            return {
                "status": "error",
                "error": str(e),
            }


def lambda_handler(event, context):
    """AWS Lambda handler for walk graph processing."""
    try:
        logger.info("Starting walk graph processing (Lambda)")
        
        processor = WalkGraphProcessor()
        result = processor.process()
        
        if result["status"] == "success":
            return {
                "statusCode": 200,
                "body": json.dumps({
                    "message": "Walk graph processing complete",
                    "metadata": result["metadata"],
                })
            }
        else:
            return {
                "statusCode": 500,
                "body": json.dumps({
                    "error": "Walk graph processing failed",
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
    parser = argparse.ArgumentParser(description="Process walk network graph")
    parser.add_argument(
        "--bucket",
        default="mapsmodes-dev-curated-data",
        help="S3 bucket for output",
    )
    
    args = parser.parse_args()
    
    logger.info("Starting walk graph processing")
    
    # Override bucket if provided
    if args.bucket:
        os.environ["S3_CURATED_BUCKET"] = args.bucket
    
    processor = WalkGraphProcessor()
    result = processor.process()
    
    if result["status"] == "success":
        logger.info("✅ Walk graph processing complete")
        logger.info(f"Metadata: {json.dumps(result['metadata'], indent=2)}")
    else:
        logger.error(f"❌ Walk graph processing failed: {result.get('error')}")
        exit(1)


if __name__ == "__main__":
    main()
