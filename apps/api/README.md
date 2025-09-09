# MapsModes API

FastAPI backend for the MapsModes platform, deployed on AWS Lambda via Mangum.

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
# Edit .env with your AWS settings
```

### Run Locally
```bash
# With SAM (recommended - matches Lambda environment)
make sam-local

# Or with uvicorn directly
poetry run uvicorn src.main:app --reload --port 8000

# Or using the Makefile from root
make api-local
```

### Testing
```bash
# Run all tests
poetry run pytest

# Run with coverage
poetry run pytest --cov=src
```

### Code Quality
```bash
# Format code
poetry run black .

# Lint code
poetry run ruff check .

# Type checking
poetry run mypy src/
```

## API Endpoints

### Health Check
- `GET /health` - API health status

### Tract Data
- `GET /tracts/summary` - Get tract summaries with metrics
  - Query params: `city`, `vintage`, `format` (geojson/topojson)

### Scatter Plot Data  
- `GET /scatter` - Get scatter plot data for correlation analysis
  - Query params: `city`, `x_metric`, `y_metric`

### Scenario Analysis
- `POST /scenario/bikelanes` - Analyze impact of new bike lanes
  - Body: GeoJSON of proposed bike lane routes

## Architecture

- **FastAPI** - Modern Python web framework
- **Mangum** - ASGI adapter for AWS Lambda
- **Boto3** - AWS SDK for Python
- **PyAthena** - Athena query interface
- **Pydantic** - Data validation and serialization

## Deployment

Deployed as AWS Lambda function behind API Gateway using AWS SAM.

```bash
# Build and deploy to dev
make sam-deploy-dev

# Deploy to production
make sam-deploy-prod

# Test local Lambda function
cd ../../infra/sam && sam local invoke MapsModesFastAPI --event events/health-check.json
```
