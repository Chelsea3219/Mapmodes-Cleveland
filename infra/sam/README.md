# MapsModes Infrastructure with AWS SAM

This directory contains the AWS SAM (Serverless Application Model) configuration for deploying the MapsModes infrastructure.

## Why SAM?

SAM provides several advantages over custom deployment scripts:

- **Local Testing**: Run the API locally with `sam local start-api`
- **Infrastructure as Code**: Single template defining all AWS resources
- **Environment Management**: Easy dev/prod environment separation
- **Built-in Best Practices**: Automatic IAM roles, logging, monitoring
- **CloudFormation Integration**: Full CloudFormation capabilities

## Prerequisites

```bash
# Install SAM CLI
pip install aws-sam-cli

# Or on macOS
brew install aws-sam-cli

# Verify installation
sam --version
```

## Quick Start

### Local Development
```bash
# Build the SAM application
make sam-build

# Run API locally (starts on port 8000)
make sam-local

# Test the API
curl http://localhost:8000/health
```

### Deploy to AWS

```bash
# Deploy to dev environment
make sam-deploy-dev

# Deploy to prod environment  
make sam-deploy-prod
```

## Architecture

The SAM template creates:

### Core Infrastructure
- **Lambda Function**: FastAPI app with Mangum adapter
- **API Gateway**: REST API with CORS enabled
- **S3 Buckets**: Raw data, curated data, topology tiles, frontend
- **CloudFront**: CDN for frontend hosting
- **Athena Workgroup**: Query execution environment
- **Glue Database**: Data catalog for curated datasets

### Security & Access
- **IAM Roles**: Least-privilege access for Lambda
- **Origin Access Identity**: Secure CloudFront to S3 access
- **Bucket Policies**: Public access controls

## Environment Configuration

### Development (dev)
- Stack: `mapsmodes-dev`
- API: `https://api-dev.mapsmodes.com`
- Frontend: `https://dev.mapsmodes.com`

### Production (prod)
- Stack: `mapsmodes-prod`
- API: `https://api.mapsmodes.com`
- Frontend: `https://mapsmodes.com`

## SAM Commands

```bash
# Build application
sam build

# Local API server
sam local start-api --port 8000

# Local Lambda function testing
sam local invoke MapsModesFastAPI --event events/test-event.json

# Deploy with prompts
sam deploy --guided

# Deploy dev environment
sam deploy --config-env default

# Deploy prod environment
sam deploy --config-env prod

# View logs
sam logs -n MapsModesFastAPI --stack-name mapsmodes-dev --tail

# Delete stack
sam delete --stack-name mapsmodes-dev
```

## Configuration Files

### `template.yaml`
Main SAM template defining all AWS resources:
- Lambda functions and API Gateway
- S3 buckets and CloudFront distribution  
- Athena workgroup and Glue database
- IAM roles and policies

### `samconfig.toml`
Environment-specific deployment configuration:
- Stack names and S3 deployment buckets
- Parameter overrides for dev/prod
- AWS profile and region settings

## Environment Variables

The Lambda function receives these environment variables:
- `ENVIRONMENT`: dev or prod
- `AWS_REGION`: Deployment region
- `ATHENA_WORKGROUP`: Athena workgroup name
- `ATHENA_DATABASE`: Glue database name
- `S3_CURATED_BUCKET`: Curated data bucket
- `S3_TOPO_BUCKET`: Topology tiles bucket

## Monitoring

### CloudWatch Logs
```bash
# View function logs
sam logs -n MapsModesFastAPI --stack-name mapsmodes-dev --tail

# View API Gateway logs
aws logs describe-log-groups --log-group-name-prefix "/aws/apigateway"
```

### CloudWatch Metrics
- Lambda duration, errors, invocations
- API Gateway 4xx/5xx errors, latency
- S3 bucket metrics

## Troubleshooting

### Common Issues

**Build Failures**
```bash
# Clean and rebuild
sam build --use-container
```

**Local API Issues**
```bash
# Check Docker is running
docker ps

# Use container runtime for dependencies
sam local start-api --use-container
```

**Deployment Issues**
```bash
# Check AWS credentials
aws sts get-caller-identity --profile AdministratorAccess-692785897483

# Validate template
sam validate

# Deploy with debug
sam deploy --debug
```

### Resource Cleanup

```bash
# Delete entire stack (dev)
sam delete --stack-name mapsmodes-dev

# Delete prod stack
sam delete --stack-name mapsmodes-prod
```

## Cost Optimization

- **Lambda**: Pay per request (free tier: 1M requests/month)
- **API Gateway**: Pay per request (free tier: 1M requests/month)  
- **S3**: Pay for storage and requests
- **CloudFront**: Pay for data transfer (free tier: 50GB/month)
- **Athena**: Pay per query ($5/TB scanned)
