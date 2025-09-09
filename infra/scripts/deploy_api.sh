#!/bin/bash
set -e

echo "Deploying MapsModes API using AWS SAM..."

# Configuration
ENVIRONMENT=${1:-dev}
SAM_DIR="infra/sam"

echo "Building SAM application..."
cd $SAM_DIR
sam build

echo "Deploying to $ENVIRONMENT environment..."
if [ "$ENVIRONMENT" = "prod" ]; then
    sam deploy --config-env prod
else
    sam deploy --config-env default
fi

echo "Getting API endpoint..."
STACK_NAME="mapsmodes-$ENVIRONMENT"
API_URL=$(aws cloudformation describe-stacks \
    --stack-name $STACK_NAME \
    --query 'Stacks[0].Outputs[?OutputKey==`ApiGatewayUrl`].OutputValue' \
    --output text \
    --profile AdministratorAccess-692785897483 \
    --region us-east-2)

echo "API deployed successfully!"
echo "API URL: $API_URL"
echo "Health check: $API_URL/health"
