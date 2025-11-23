#!/bin/bash
# Script to build and push the Walk Graph Processing Lambda Docker image to ECR

set -e

# Configuration
PROJECT_NAME="${PROJECT_NAME:-mapsmodes}"
ENVIRONMENT="${ENVIRONMENT:-dev}"
AWS_REGION="${AWS_REGION:-us-east-2}"
AWS_PROFILE="${AWS_PROFILE:-mapmodes}"

# Derived variables
REPO_NAME="${PROJECT_NAME}-${ENVIRONMENT}-walk-graph"
IMAGE_TAG="${IMAGE_TAG:-latest}"

echo "Building Walk Graph Processing Lambda Container"
echo "Project: ${PROJECT_NAME}"
echo "Environment: ${ENVIRONMENT}"
echo "Region: ${AWS_REGION}"
echo "Repository: ${REPO_NAME}"
echo "Tag: ${IMAGE_TAG}"

# Get AWS account ID
AWS_ACCOUNT_ID=$(aws sts get-caller-identity --profile ${AWS_PROFILE} --query Account --output text)
echo "AWS Account: ${AWS_ACCOUNT_ID}"

# ECR repository URI
ECR_REPO_URI="${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com/${REPO_NAME}"

# Check if ECR repository exists, create if not
echo ""
echo "Checking ECR repository..."
if ! aws ecr describe-repositories --repository-names ${REPO_NAME} --region ${AWS_REGION} --profile ${AWS_PROFILE} 2>/dev/null; then
    echo "Creating ECR repository: ${REPO_NAME}"
    aws ecr create-repository \
        --repository-name ${REPO_NAME} \
        --region ${AWS_REGION} \
        --profile ${AWS_PROFILE} \
        --image-scanning-configuration scanOnPush=true \
        --encryption-configuration encryptionType=AES256
    echo "Repository created successfully"
else
    echo "Repository already exists"
fi

# Login to ECR
echo ""
echo "Logging in to ECR..."
aws ecr get-login-password --region ${AWS_REGION} --profile ${AWS_PROFILE} | \
    docker login --username AWS --password-stdin ${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com

# Build Docker image
echo ""
echo "Building Docker image..."
cd ../../apps/etl
docker build --platform linux/amd64 -t ${REPO_NAME}:${IMAGE_TAG} .

# Tag image for ECR
echo ""
echo "Tagging image for ECR..."
docker tag ${REPO_NAME}:${IMAGE_TAG} ${ECR_REPO_URI}:${IMAGE_TAG}

# Push to ECR
echo ""
echo "Pushing image to ECR..."
docker push ${ECR_REPO_URI}:${IMAGE_TAG}

echo "Image successfully pushed to ECR!"
echo "Image URI: ${ECR_REPO_URI}:${IMAGE_TAG}"
echo ""
echo "Update Lambda function to use this image"
echo "Or run: sam build && sam deploy --profile ${AWS_PROFILE}"
