#!/bin/bash
set -e

echo "Deploying MapsModes web frontend to S3/CloudFront..."

# Configuration
WEB_DIR="apps/web"
BUCKET_NAME="mapsmodes-dev-frontend"  # Updated to match deployed bucket
ENVIRONMENT="${ENVIRONMENT:-dev}"
REGION="us-east-2"
PROFILE="${AWS_PROFILE:-mapmodes}"

# Build the application
echo "Building web application..."
cd $WEB_DIR
npm run build

# Sync to S3
echo "Uploading to S3 bucket: $BUCKET_NAME"
aws s3 sync dist/ s3://$BUCKET_NAME/ \
    --delete \
    --region $REGION \
    --profile $PROFILE

# Set proper content types
aws s3 cp s3://$BUCKET_NAME/ s3://$BUCKET_NAME/ \
    --exclude "*" \
    --include "*.html" \
    --metadata-directive REPLACE \
    --content-type "text/html" \
    --cache-control "public, max-age=0, must-revalidate" \
    --recursive \
    --region $REGION \
    --profile $PROFILE

aws s3 cp s3://$BUCKET_NAME/ s3://$BUCKET_NAME/ \
    --exclude "*" \
    --include "*.js" \
    --metadata-directive REPLACE \
    --content-type "application/javascript" \
    --cache-control "public, max-age=31536000, immutable" \
    --recursive \
    --region $REGION \
    --profile $PROFILE

aws s3 cp s3://$BUCKET_NAME/ s3://$BUCKET_NAME/ \
    --exclude "*" \
    --include "*.css" \
    --metadata-directive REPLACE \
    --content-type "text/css" \
    --cache-control "public, max-age=31536000, immutable" \
    --recursive \
    --region $REGION \
    --profile $PROFILE

# NOTE: CloudFront distribution not yet deployed
# Uncomment when CloudFront is added back to SAM template
# echo "Invalidating CloudFront distribution: $DISTRIBUTION_ID"
# aws cloudfront create-invalidation \
#     --distribution-id $DISTRIBUTION_ID \
#     --paths "/*" \
#     --region $REGION \
#     --profile $PROFILE

echo "Frontend deployment complete!"
echo "Application available at: http://$BUCKET_NAME.s3-website.$REGION.amazonaws.com"
