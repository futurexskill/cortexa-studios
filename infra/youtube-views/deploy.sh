#!/usr/bin/env bash
# Create or update the hourly job that writes views.json for thecortexa.com.
# Usage: YOUTUBE_API_KEY=... ./infra/youtube-views/deploy.sh
set -euo pipefail

: "${YOUTUBE_API_KEY:?set YOUTUBE_API_KEY}"
REGION=us-east-1
ACCOUNT=295470186437
BUCKET=cortexa-site-295470186437
FN=cortexa-youtube-views
ROLE=cortexa-youtube-views-role
RULE=cortexa-youtube-views-hourly
DIR="$(cd "$(dirname "$0")" && pwd)"
ZIP="$(mktemp -d)/fn.zip"

(cd "$DIR" && zip -q "$ZIP" lambda_function.py)

# IAM role: logs + read index.html + write views.json, nothing else
if ! aws iam get-role --role-name "$ROLE" >/dev/null 2>&1; then
  aws iam create-role --role-name "$ROLE" --assume-role-policy-document '{
    "Version":"2012-10-17","Statement":[{"Effect":"Allow",
    "Principal":{"Service":"lambda.amazonaws.com"},"Action":"sts:AssumeRole"}]}' >/dev/null
  aws iam attach-role-policy --role-name "$ROLE" \
    --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
  sleep 10  # let the new role propagate before Lambda uses it
fi
aws iam put-role-policy --role-name "$ROLE" --policy-name site-views --policy-document "{
  \"Version\":\"2012-10-17\",\"Statement\":[
   {\"Effect\":\"Allow\",\"Action\":\"s3:GetObject\",\"Resource\":\"arn:aws:s3:::$BUCKET/index.html\"},
   {\"Effect\":\"Allow\",\"Action\":\"s3:PutObject\",\"Resource\":\"arn:aws:s3:::$BUCKET/views.json\"}]}"

ENV="Variables={BUCKET=$BUCKET,YOUTUBE_API_KEY=$YOUTUBE_API_KEY}"
if aws lambda get-function --function-name "$FN" --region "$REGION" >/dev/null 2>&1; then
  aws lambda update-function-code --function-name "$FN" --zip-file "fileb://$ZIP" --region "$REGION" >/dev/null
  aws lambda wait function-updated --function-name "$FN" --region "$REGION"
  aws lambda update-function-configuration --function-name "$FN" --environment "$ENV" --region "$REGION" >/dev/null
else
  aws lambda create-function --function-name "$FN" --runtime python3.12 \
    --handler lambda_function.lambda_handler --role "arn:aws:iam::$ACCOUNT:role/$ROLE" \
    --zip-file "fileb://$ZIP" --timeout 30 --memory-size 128 \
    --environment "$ENV" --region "$REGION" >/dev/null
fi
aws lambda wait function-updated --function-name "$FN" --region "$REGION" 2>/dev/null \
  || aws lambda wait function-active --function-name "$FN" --region "$REGION"

# Hourly trigger
aws events put-rule --name "$RULE" --schedule-expression "rate(1 hour)" --region "$REGION" >/dev/null
aws lambda add-permission --function-name "$FN" --statement-id events-hourly \
  --action lambda:InvokeFunction --principal events.amazonaws.com \
  --source-arn "arn:aws:events:$REGION:$ACCOUNT:rule/$RULE" --region "$REGION" >/dev/null 2>&1 || true
aws events put-targets --rule "$RULE" --region "$REGION" \
  --targets "Id=1,Arn=arn:aws:lambda:$REGION:$ACCOUNT:function:$FN" >/dev/null

# Run once now so views.json exists immediately
aws lambda invoke --function-name "$FN" --region "$REGION" /dev/stdout
echo
