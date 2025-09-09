# MapsModes Infrastructure

**Simple AWS SAM configuration** for the MapsModes platform - optimized for small project development.

## Why SAM-Only?

For a small project like MapsModes, a **single SAM template** provides:
- ✅ **Simple deployment** - one command deploys everything
- ✅ **Local testing** - exact Lambda runtime matching
- ✅ **Easy debugging** - unified logs and metrics
- ✅ **Cost effective** - serverless scaling
- ✅ **Less maintenance** - no multiple tool coordination

## Architecture

- **Lambda Functions**: API backend and ETL jobs
- **API Gateway**: REST API endpoint  
- **S3 Buckets**: Raw data, curated data, topology tiles, frontend hosting
- **CloudFront**: CDN for frontend distribution
- **Athena**: Query engine for data analysis
- **EventBridge**: Scheduled ETL job orchestration

## Prerequisites

- AWS CLI configured with SSO profile: `AdministratorAccess-692785897483`
- AWS SAM CLI
- AWS account: `692785897483`
- Region: `us-east-2`

## Setup

### AWS Configuration
```bash
aws configure sso
# Profile name: AdministratorAccess-692785897483
# SSO start URL: [your-org-sso-url]
# SSO region: us-east-2
# Account ID: 692785897483
# Role name: AdministratorAccess
# CLI default region: us-east-2
```

### SAM Deployment
```bash
cd infra/sam
sam build
sam deploy --guided  # First time setup
sam deploy --config-env default  # Subsequent deploys
```

## Local Development

```bash
# Run API locally
make sam-local

# Test ETL functions
make sam-invoke-etl

# Build application
make sam-build
```

## Environments

### Development (`envs/dev/`)
- Single region deployment
- Reduced redundancy for cost savings
- Debug logging enabled

### Production (`envs/prod/`)
- Multi-AZ deployment
- Enhanced monitoring and alerting
- Backup and disaster recovery

## Modules

### S3 (`modules/s3/`)
- Raw data bucket with lifecycle policies
- Curated data bucket for processed datasets
- Topology tiles bucket for map data
- Frontend hosting bucket with CloudFront

### Lambda API (`modules/lambda_api/`)
- FastAPI application via Mangum
- Auto-scaling configuration
- VPC configuration for database access

### Lambda ETL (`modules/lambda_etl/`)
- Data processing functions
- EventBridge triggers
- Error handling and retry logic

### Athena (`modules/athena/`)
- Query workgroup configuration
- Cost controls and query limits
- Result bucket configuration

## Deployment

### Infrastructure
```bash
# Plan changes
make plan

# Apply changes
terraform apply

# Format and validate
make infra-fmt
```

### Applications
```bash
# Deploy API
make deploy-api

# Deploy frontend
make deploy-web
```

## Monitoring

- **CloudWatch Logs**: Application and infrastructure logs
- **CloudWatch Metrics**: Performance and cost monitoring
- **X-Ray**: Distributed tracing for Lambda functions
- **Cost Explorer**: Infrastructure cost tracking

## Security

- **IAM Roles**: Least privilege access for Lambda functions
- **VPC**: Network isolation for sensitive resources
- **SSM Parameter Store**: Secure storage for configuration
- **CloudTrail**: API call auditing and compliance

## Cost Optimization

- **S3 Intelligent Tiering**: Automatic cost optimization
- **Lambda Provisioned Concurrency**: Reserved capacity for performance
- **Athena Query Optimization**: Partitioned data for efficient queries
- **CloudFront Caching**: Reduced origin requests
