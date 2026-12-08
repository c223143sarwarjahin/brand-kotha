#!/usr/bin/env bash
# Runs automatically on LocalStack startup (mounted at
# /etc/localstack/init/ready.d/) — creates the media bucket so the
# MediaStorage S3 adapter has somewhere to write from the first request.
set -e

BUCKET="${S3_BUCKET:-brandkotha-media}"

awslocal s3 mb "s3://${BUCKET}" 2>/dev/null || true
echo "LocalStack S3 ready: bucket '${BUCKET}'"
