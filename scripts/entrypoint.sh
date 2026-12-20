#!/usr/bin/env bash
set -e

if [ "${RUN_MIGRATIONS:-false}" = "true" ]; then
  echo "Waiting for PostgreSQL at ${POSTGRES_HOST:-db}:${POSTGRES_PORT:-5432}..."
  until python -c "import socket; s = socket.create_connection(('${POSTGRES_HOST:-db}', int('${POSTGRES_PORT:-5432}')), timeout=2); s.close()" 2>/dev/null; do
    sleep 1
  done

  echo "Running database migrations..."
  python manage.py migrate --noinput

  echo "Collecting static files..."
  python manage.py collectstatic --noinput

  if [ "${USE_S3_STORAGE:-False}" = "True" ] && [ -n "${AWS_S3_ENDPOINT_URL:-}" ]; then
    echo "Waiting for MinIO and ensuring S3 bucket exists..."
    until python -c "import socket; s = socket.create_connection(('minio', 9000), timeout=2); s.close()" 2>/dev/null; do
      sleep 1
    done
    python -c "
import os, boto3
from botocore.exceptions import ClientError
s3 = boto3.client('s3', endpoint_url=os.environ['AWS_S3_ENDPOINT_URL'], aws_access_key_id=os.environ['AWS_ACCESS_KEY_ID'], aws_secret_access_key=os.environ['AWS_SECRET_ACCESS_KEY'], region_name=os.environ.get('AWS_S3_REGION_NAME', 'us-east-1'))
bucket = os.environ.get('AWS_STORAGE_BUCKET_NAME', 'coursemarket-media')
try:
    s3.head_bucket(Bucket=bucket)
except ClientError:
    s3.create_bucket(Bucket=bucket)
"
  fi

  if [ "${SEED_DEMO_DATA:-true}" = "true" ]; then
    echo "Seeding demo data (idempotent)..."
    python manage.py seed_data
  fi
fi

exec "$@"

