import boto3
from botocore.exceptions import BotoCoreError, ClientError
from app.config import get_settings


def upload_bytes(data: bytes, key: str, content_type: str) -> str:
    settings = get_settings()
    required = [settings.aws_access_key_id, settings.aws_secret_access_key, settings.s3_bucket]
    if not all(required):
        raise RuntimeError("AWS S3 configuration is incomplete")
    client = boto3.client(
        "s3",
        region_name=settings.aws_region,
        aws_access_key_id=settings.aws_access_key_id,
        aws_secret_access_key=settings.aws_secret_access_key,
    )
    try:
        client.put_object(Bucket=settings.s3_bucket, Key=key, Body=data, ContentType=content_type)
    except (BotoCoreError, ClientError) as exc:
        raise RuntimeError(f"S3 upload failed: {exc}") from exc
    return f"https://{settings.s3_bucket}.s3.{settings.aws_region}.amazonaws.com/{key}"
