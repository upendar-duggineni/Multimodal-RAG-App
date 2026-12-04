import boto3
from botocore.exceptions import BotoCoreError, ClientError
from app.config import get_settings


def _s3_client():
    settings = get_settings()
    required = [settings.aws_access_key_id, settings.aws_secret_access_key, settings.s3_bucket]
    if not all(required):
        raise RuntimeError("AWS S3 configuration is incomplete")
    return boto3.client(
        "s3",
        region_name=settings.aws_region,
        aws_access_key_id=settings.aws_access_key_id,
        aws_secret_access_key=settings.aws_secret_access_key,
    )


def delete_object(key: str) -> tuple[bool, str]:
    """
    Best-effort S3 delete. Returns (deleted, message).

    Upload-only credentials usually lack s3:DeleteObject; in that case the
    object stays until the bucket's lifecycle rule expires it.
    """
    settings = get_settings()
    prefix = settings.s3_user_prefix.strip("/") + "/"
    if not key or not key.startswith(prefix):
        return False, "No S3 object under this app's prefix to delete."
    try:
        _s3_client().delete_object(Bucket=settings.s3_bucket, Key=key)
        return True, "Original file deleted from S3."
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code in ("AccessDenied", "403"):
            return False, (
                "S3 credentials cannot delete objects; the original file "
                "will expire via the bucket lifecycle rule."
            )
        return False, f"S3 delete failed: {code or exc}"
    except (BotoCoreError, RuntimeError) as exc:
        return False, f"S3 delete failed: {exc}"


def upload_bytes(data: bytes, key: str, content_type: str) -> str:
    settings = get_settings()
    client = _s3_client()
    try:
        client.put_object(Bucket=settings.s3_bucket, Key=key, Body=data, ContentType=content_type)
    except (BotoCoreError, ClientError) as exc:
        raise RuntimeError(f"S3 upload failed: {exc}") from exc
    return f"https://{settings.s3_bucket}.s3.{settings.aws_region}.amazonaws.com/{key}"
