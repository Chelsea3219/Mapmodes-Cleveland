# MapsModes ETL

Data processing pipeline for the MapsModes platform.

## Components

### ETL Jobs
- **ACS Ingest** (`jobs/acs_ingest.py`) - Download and process American Community Survey data
- **OSM Extract** (`jobs/osm_extract.py`) - Extract and process OpenStreetMap data
- **Aggregate Indices** (`jobs/aggregate_indices.py`) - Compute walkability/bikeability indices
- **Publish Tract Summary** (`jobs/publish_tract_summary.py`) - Generate final tract summaries
- **Generate Street Geometries** (`jobs/generate_street_geometries.py`) - Pre-compute full OSM street geometries for walk score visualization
- **Process Walk Graph** (`jobs/process_walk_graph.py`) - Download and cache OSMnx walk network graph for navigation

### Shared Libraries
- **AWS Helpers** (`libs/aws_utils.py`) - S3, Athena, and Lambda utilities
- **Geometry Helpers** (`libs/geo_utils.py`) - Spatial data processing utilities
- **Data Validation** (`libs/validators.py`) - Data quality checks

## Development

### Setup
```bash
poetry install
poetry shell
```

### Environment Variables
Copy `../.env.example` to `.env` and configure:
```bash
cp ../../.env.example .env
# Edit .env with your AWS and API keys
```

### Running Jobs
```bash
# Run individual ETL job
poetry run python jobs/acs_ingest.py

# Run with specific city
poetry run python jobs/osm_extract.py --city cleveland
```

### Testing
```bash
# Run all tests
poetry run pytest

# Run specific test module
poetry run pytest tests/test_geo_utils.py
```

## Data Pipeline

1. **ACS Ingest** - Download census tract demographics
2. **OSM Extract** - Download street network and POI data
3. **Aggregate Indices** - Calculate walkability/bikeability scores
4. **Publish Summary** - Generate final tract-level summaries
5. **Generate Street Geometries** (Weekly) - Pre-compute full OSM geometries for heatmap visualization
6. **Process Walk Graph** (Weekly) - Download and cache walk network graph for navigation API

## AWS Deployment

ETL jobs are deployed as AWS Lambda functions with scheduled triggers:
- **ACS Ingest** - Monthly on 1st at 6 AM UTC
- **OSM Extract** - Monthly on 1st at 7 AM UTC
- **Aggregate Indices** - Monthly on 1st at 8 AM UTC
- **Publish Summary** - Monthly on 1st at 9 AM UTC
- **Generate Street Geometries** - Weekly on Mondays at 10 AM UTC
- **Process Walk Graph** - Weekly on Mondays at 11 AM UTC

```bash
# Deploy all ETL functions
make sam-deploy-dev

# Test functions locally
make sam-invoke-etl

# Invoke specific function
cd infra/sam && sam local invoke ACSIngestFunction --event events/acs-ingest.json
```

## Data Sources

- **American Community Survey (ACS)** - Demographics and commute patterns
- **OpenStreetMap (OSM)** - Street networks and points of interest
- **Census TIGER** - Tract boundaries and geographic data
