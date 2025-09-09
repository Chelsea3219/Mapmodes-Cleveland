# Deployment Guide

This guide walks through deploying the MapsModes application to AWS.

## Prerequisites

### 1. AWS Account Setup
- AWS account with appropriate permissions
- AWS CLI installed and configured
- AWS SAM CLI installed

### 2. Development Tools
- Python 3.12+ with Poetry
- Node.js 18+ with npm
- Docker (for local SAM testing)
- Git

## AWS Configuration

### Option 1: AWS SSO (Recommended)
```bash
aws configure sso
# Follow the prompts to set up your SSO profile
# Set the profile name as 'default' or update samconfig.toml
```

### Option 2: Access Keys
```bash
aws configure
# Enter your Access Key ID and Secret Access Key
```

### Verify Configuration
```bash
aws sts get-caller-identity
```

## Environment Setup

### 1. Clone Repository
```bash
git clone <repository-url>
cd CSDS395-Senior-Project
```

### 2. Install Dependencies
```bash
make setup
```

### 3. Configure Environment Variables
```bash
# Copy template files
cp .env.example apps/api/.env
cp .env.example apps/web/.env

# Edit the files with your specific values
# Key variables to update:
# - AWS_PROFILE (your AWS profile name)
# - CENSUS_API_KEY (get from census.gov)
# - VITE_MAPBOX_TOKEN (optional, for maps)
```

## Deployment Steps

### 1. Build SAM Application
```bash
make sam-build
```

### 2. Deploy Infrastructure (First Time)
```bash
# This will create all AWS resources
make sam-deploy-dev
```

Expected resources created:
- Lambda functions (API + 4 ETL functions)
- API Gateway
- S3 buckets (raw data, curated data, frontend, topology tiles, athena results)
- Athena workgroup
- Glue database
- EventBridge schedules

### 3. Deploy Frontend
```bash
make deploy-web
```

### 4. Verify Deployment

#### Test API
```bash
# Get the API URL from SAM output, then test:
curl https://your-api-gateway-url.execute-api.us-east-2.amazonaws.com/dev/health

# Should return: {"status":"healthy","message":"MapsModes API is running"}
```

#### Test Frontend
Visit the frontend URL from SAM output:
```
http://mapsmodes-dev-frontend.s3-website.us-east-2.amazonaws.com
```

#### Test ETL Functions
```bash
aws lambda invoke --function-name mapsmodes-dev-acs-ingest output.json
cat output.json
```

## Subsequent Deployments

### Deploy Everything
```bash
make deploy-all
```

### Deploy Only API Changes
```bash
make sam-deploy-dev
```

### Deploy Only Frontend Changes
```bash
make deploy-web
```

## Environment-Specific Deployments

### Development Environment
```bash
make sam-deploy-dev
```
- Creates resources with `mapsmodes-dev-*` naming
- Uses development configuration

### Production Environment
```bash
make sam-deploy-prod
```
- Creates resources with `mapsmodes-prod-*` naming
- Uses production configuration
- May require additional approvals/reviews

## Troubleshooting

### Common Issues

#### 1. AWS Permissions
If you get permission errors:
```bash
# Verify your AWS identity
aws sts get-caller-identity

# Check if you can list S3 buckets
aws s3 ls
```

Required permissions:
- Lambda (create, update, invoke)
- API Gateway (create, update)
- S3 (create buckets, put objects)
- IAM (create roles, policies)
- Athena (create workgroups)
- EventBridge (create rules)

#### 2. SAM Build Failures
```bash
# Clean build artifacts and retry
cd infra/sam
sam build --use-container
```

#### 3. Deployment Timeout
If deployment takes too long:
```bash
# Check CloudFormation status
aws cloudformation describe-stacks --stack-name mapsmodes-dev
```

#### 4. CORS Issues
If frontend can't connect to API, check:
- API Gateway CORS configuration
- Frontend deployment URL matches CORS origins
- Both dev and prod environments have correct origins

### Debug Commands

#### View SAM Logs
```bash
sam logs -n MapsModesFastAPI --stack-name mapsmodes-dev --tail
```

#### Check Lambda Function
```bash
aws lambda get-function --function-name mapsmodes-dev-acs-ingest
```

#### List S3 Buckets
```bash
aws s3 ls | grep mapsmodes
```

## Resource Cleanup

### Delete Development Environment
```bash
aws cloudformation delete-stack --stack-name mapsmodes-dev
```

### Delete S3 Buckets (Manual)
SAM won't delete S3 buckets with DeletionPolicy: Retain. Delete manually:
```bash
aws s3 rm s3://mapsmodes-dev-raw-data --recursive
aws s3 rb s3://mapsmodes-dev-raw-data

aws s3 rm s3://mapsmodes-dev-curated-data --recursive  
aws s3 rb s3://mapsmodes-dev-curated-data

# Repeat for other buckets
```

## Production Considerations

### 1. Custom Domain
For production, consider:
- CloudFront distribution for frontend
- Custom domain with Route 53
- SSL certificate with ACM

### 2. Monitoring
Set up:
- CloudWatch alarms
- SNS notifications
- AWS X-Ray tracing

### 3. Security
- API keys for external APIs
- VPC for Lambda functions (if needed)
- Secrets Manager for sensitive data

### 4. Cost Optimization
- Review Lambda memory settings
- Set up S3 lifecycle policies
- Monitor Athena query costs

## Support

For deployment issues:
1. Check this documentation
2. Review CloudFormation events in AWS Console
3. Check application logs in CloudWatch
4. Create an issue in the repository with error details
