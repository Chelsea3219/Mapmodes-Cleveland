# MapsModes

A data-driven platform for measuring neighborhood walkability, bikeability, and transit accessibility. Built with AWS serverless architecture for scalability and cost-effectiveness.

## Architecture

This is a monorepo containing:
- **apps/api**: FastAPI backend (deployed on AWS Lambda)
- **apps/etl**: Data processing jobs (AWS Lambda functions with scheduled triggers)
- **apps/web**: React TypeScript frontend (deployed on S3 static hosting)
- **infra/sam**: AWS SAM infrastructure as code
- **packages/contracts**: OpenAPI spec and generated clients

### Live Demo
- **Frontend**: [http://mapsmodes-dev-frontend.s3-website.us-east-2.amazonaws.com](http://mapsmodes-dev-frontend.s3-website.us-east-2.amazonaws.com)
- **API Documentation**: [https://dd10zea9d4.execute-api.us-east-2.amazonaws.com/dev/docs](https://dd10zea9d4.execute-api.us-east-2.amazonaws.com/dev/docs)

## Quick Start

### Prerequisites
- **Python 3.12+** with Poetry
- **Node.js 18+** with npm
- **AWS CLI** with configured profile
- **AWS SAM CLI**
- **Docker** (for local testing with SAM)

### Initial Setup

1. **Clone and Install Dependencies**
```bash
git clone <repository-url>
cd CSDS395-Senior-Project
make setup
```

2. **Configure AWS Authentication**
```bash
# Configure AWS SSO (recommended)
aws configure sso

# Or configure with access keys
aws configure
```

3. **Environment Variables**
Copy `.env.example` to each app directory and update values:
```bash
cp .env.example apps/api/.env
cp .env.example apps/web/.env
# Edit the .env files with your specific values
```

### 🛠️ Development Workflow

#### Local Development
```bash
# Run frontend (with hot reload)
make run

# Run API locally with SAM (recommended)
make api-local

# Alternative: Run individual services
cd apps/web && npm run dev      # Frontend on localhost:5173
cd apps/api && poetry run uvicorn src.main:app --reload  # API on localhost:8000
```

#### Testing
```bash
make lint     # Lint all code
make test     # Run all tests
make build    # Build frontend for production
```

### ☁️ AWS Deployment

#### First-Time Deployment

1. **Build and Deploy Infrastructure**
```bash
make sam-build
make sam-deploy-dev
```

2. **Deploy Frontend**
```bash
make deploy-web
```

3. **Complete Deployment** (API + Frontend)
```bash
make deploy-all
```

#### Subsequent Deployments
```bash
# Deploy everything
make deploy-all

# Deploy only API changes
make sam-deploy-dev

# Deploy only frontend changes  
make deploy-web
```

### 🧪 Testing Deployed Services

After deployment, test your endpoints:
```bash
# API Health Check
curl https://your-api-url.execute-api.us-east-2.amazonaws.com/dev/health

# Test ETL Functions
aws lambda invoke --function-name mapsmodes-dev-acs-ingest output.json
```

## 📁 Project Structure

```
mapsmodes/
├─ apps/
│  ├─ api/                    # FastAPI backend
│  │  ├─ src/
│  │  │  ├─ routers/         # API endpoints
│  │  │  ├─ core/            # Configuration
│  │  │  └─ main.py          # Application entry point
│  │  ├─ requirements.txt    # Python dependencies for Lambda
│  │  └─ pyproject.toml      # Poetry configuration
│  ├─ etl/                   # Data processing
│  │  ├─ jobs/               # ETL Lambda functions
│  │  ├─ libs/               # Shared utilities
│  │  └─ requirements.txt    # Python dependencies
│  └─ web/                   # React frontend
│     ├─ src/                # Source code
│     ├─ dist/               # Built assets (created by build)
│     └─ package.json        # Node.js dependencies
├─ infra/
│  ├─ sam/                   # AWS SAM templates
│  │  ├─ template.yaml       # Infrastructure definition
│  │  └─ samconfig.toml      # Deployment configuration
│  └─ scripts/               # Deployment scripts
│     ├─ deploy_api.sh       # API deployment script
│     └─ deploy_web.sh       # Frontend deployment script
├─ packages/
│  ├─ contracts/             # OpenAPI specifications
│  └─ shared-types/          # Shared TypeScript types
├─ .github/workflows/        # CI/CD pipelines
└─ Makefile                  # Build automation
```

## 🔧 Available Commands

### Development
| Command | Description |
|---------|-------------|
| `make setup` | Install all dependencies |
| `make run` | Run frontend dev server |
| `make api-local` | Run API locally with SAM |
| `make lint` | Lint all code |
| `make test` | Run all tests |
| `make build` | Build frontend for production |

### AWS Deployment
| Command | Description |
|---------|-------------|
| `make sam-build` | Build SAM application |
| `make sam-deploy-dev` | Deploy API to dev environment |
| `make sam-deploy-prod` | Deploy API to prod environment |
| `make deploy-web` | Deploy frontend to S3 |
| `make deploy-all` | Deploy both API and frontend |
| `make sam-invoke-etl` | Test ETL functions locally |

### Infrastructure Testing
| Command | Description |
|---------|-------------|
| `sam local start-api` | Start API Gateway locally |
| `sam local invoke FunctionName` | Test specific Lambda function |

## Infrastructure Overview

### AWS Services Used
- **AWS Lambda**: Serverless compute for API and ETL
- **API Gateway**: HTTP API endpoints with CORS
- **S3**: Static website hosting and data storage
- **Athena**: SQL queries on data lake
- **Glue**: Data catalog and schema management
- **EventBridge**: Scheduled ETL triggers
- **CloudWatch**: Logging and monitoring

### Environments
- **Dev**: `mapsmodes-dev-*` (deployed)
- **Prod**: `mapsmodes-prod-*` (configured)

### Resource Naming Convention
- Stack: `mapsmodes-{environment}`
- Resources: `mapsmodes-{environment}-{service}`
- Example: `mapsmodes-dev-frontend`, `mapsmodes-dev-api`

## Environment Configuration

### Required Environment Variables

#### API Configuration (apps/api/.env)
```bash
AWS_REGION=us-east-2
AWS_PROFILE=your-aws-profile-name
ATHENA_WORKGROUP=mapsmodes-workgroup
ATHENA_DATABASE=mapsmodes_curated
S3_RAW_BUCKET=mapsmodes-raw-data
S3_CURATED_BUCKET=mapsmodes-curated-data
CENSUS_API_KEY=your_census_api_key_here
```

#### Web Configuration (apps/web/.env)
```bash
VITE_API_BASE_DEV=https://your-api-url.execute-api.us-east-2.amazonaws.com/dev
VITE_API_BASE_PROD=https://your-api-url.execute-api.us-east-2.amazonaws.com/prod
VITE_MAPBOX_TOKEN=pk.your_mapbox_token_here
```

## 🤝 Contributing

1. **Create a feature branch**
   ```bash
   git checkout -b feature/your-feature-name
   ```

2. **Make your changes**
   - Follow existing code patterns
   - Add tests for new functionality
   - Update documentation as needed

3. **Test your changes**
   ```bash
   make lint
   make test
   make build
   ```

4. **Test deployment locally**
   ```bash
   make api-local  # Test API changes
   make run        # Test frontend changes
   ```

5. **Submit a pull request**
   - Ensure CI/CD passes
   - Include deployment notes if infrastructure changes

See [CONTRIBUTING.md](CONTRIBUTING.md) for detailed guidelines.

## 📚 Additional Resources

- **[Deployment Guide](docs/DEPLOYMENT.md)** - Complete deployment walkthrough
- [AWS SAM Documentation](https://docs.aws.amazon.com/serverless-application-model/)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [React Documentation](https://react.dev/)
- [API Documentation (Live)](https://dd10zea9d4.execute-api.us-east-2.amazonaws.com/dev/docs)
