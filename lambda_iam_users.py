import os
import logging
from datetime import datetime, timezone
from typing import List, Dict

import boto3
from botocore.exceptions import BotoCoreError, ClientError


# Configure structured logging
logger = logging.getLogger()
if not logger.handlers:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
else:
    logger.setLevel(logging.INFO)


# Create AWS clients outside the handler for connection reuse (Lambda best practice)
iam_client = boto3.client("iam")
s3_client = boto3.client("s3")
sns_client = boto3.client("sns")


def _get_today_date_folder() -> str:
    """Return the UTC date folder string, e.g., '2025-10-31'."""
    return datetime.now(timezone.utc).date().isoformat()


def _generate_timestamped_filename(base_name: str = "iam_users_report.txt") -> str:
    """Generate a unique filename with minutes and seconds appended.
    
    Args:
        base_name: Base filename (default: 'iam_users_report.txt')
    
    Returns:
        Filename with timestamp, e.g., 'iam_users_report_143052.txt'
    """
    now = datetime.now(timezone.utc)
    # Extract HHMMSS from timestamp (e.g., 14:30:52 -> 143052)
    timestamp_suffix = now.strftime("%H%M%S")
    # Insert timestamp before file extension
    if "." in base_name:
        name, ext = base_name.rsplit(".", 1)
        return f"{name}_{timestamp_suffix}.{ext}"
    return f"{base_name}_{timestamp_suffix}"


def _list_all_iam_users() -> List[Dict[str, str]]:
    """List all IAM users with name, ARN, and creation date using pagination.

    Returns:
        A list of dictionaries with keys: 'UserName', 'Arn', 'CreateDate' (ISO 8601)
    """
    paginator = iam_client.get_paginator("list_users")
    users: List[Dict[str, str]] = []

    for page in paginator.paginate():
        for user in page.get("Users", []):
            users.append(
                {
                    "UserName": user.get("UserName", ""),
                    "Arn": user.get("Arn", ""),
                    # Normalize to ISO format; CreateDate is a datetime
                    "CreateDate": user.get("CreateDate").astimezone(timezone.utc).isoformat() if user.get("CreateDate") else "",
                }
            )

    return users


def _build_report_content(users: List[Dict[str, str]]) -> str:
    """Build a human-readable report content for IAM users.

    Args:
        users: List of user dictionaries

    Returns:
        Report string
    """
    header_lines = [
        "IAM Users Report",
        f"Generated (UTC): {datetime.now(timezone.utc).isoformat()}",
        f"Total Users: {len(users)}",
        "",
        "UserName | Arn | CreateDate (UTC)",
        "-" * 120,
    ]

    body_lines = [f"{u['UserName']} | {u['Arn']} | {u['CreateDate']}" for u in users]

    return "\n".join(header_lines + body_lines) + "\n"


def _write_report_to_tmp(content: str, filename: str = "iam_users_report.txt") -> str:
    """Write report content to /tmp and return the file path."""
    tmp_path = f"/tmp/{filename}"
    with open(tmp_path, "w", encoding="utf-8") as f:
        f.write(content)
    return tmp_path


def _upload_to_s3(file_path: str, bucket_name: str, object_key: str) -> None:
    """Upload a local file to S3 at the given key."""
    s3_client.upload_file(file_path, bucket_name, object_key)


def _publish_to_sns(topic_arn: str, message: str, subject: str = "GRC Evidence Report") -> None:
    """Publish a message to an SNS topic.
    
    Args:
        topic_arn: The ARN of the SNS topic
        message: The message content to publish
        subject: Optional subject line for the message
    """
    sns_client.publish(
        TopicArn=topic_arn,
        Message=message,
        Subject=subject
    )


def lambda_handler(event, context):  # type: ignore[unused-argument]
    """AWS Lambda entry point.

    Behavior:
      - Lists all IAM users (name, ARN, creation date)
      - Saves to '/tmp/iam_users_report_<timestamp>.txt'
      - Uploads to S3 bucket under 'evidence/YYYY-MM-DD/'
      - Publishes success/failure message to SNS topic
      - Logs success including the S3 object key
    """
    # Allow override via env var but default as requested
    bucket_name = os.getenv("S3_BUCKET_NAME", "grc-engineer-buckets")
    topic_arn = os.getenv("SNS_TOPIC_ARN", "arn:aws:sns:us-east-1:749715478421:GRCTop1")
    
    date_folder = _get_today_date_folder()
    timestamped_filename = _generate_timestamped_filename()
    s3_prefix = f"evidence/{date_folder}/"
    object_key = f"{s3_prefix}{timestamped_filename}"

    try:
        users = _list_all_iam_users()
        report = _build_report_content(users)
        local_path = _write_report_to_tmp(report, timestamped_filename)
        _upload_to_s3(local_path, bucket_name, object_key)

        # Send success notification to SNS
        success_message = f"GRC Evidence Uploaded Successfully\n\nBucket: {bucket_name}\nKey: {object_key}\nUser Count: {len(users)}"
        try:
            _publish_to_sns(topic_arn, success_message, "GRC Evidence Uploaded Successfully")
            logger.info("Success notification sent to SNS topic: %s", topic_arn)
        except Exception as sns_err:
            # Log SNS failure but don't fail the entire operation
            logger.error("Failed to send success notification to SNS: %s", str(sns_err))

        logger.info("IAM users report uploaded successfully.")
        logger.info("Bucket: %s | Key: %s | Users: %d", bucket_name, object_key, len(users))

        return {
            "statusCode": 200,
            "body": {
                "message": "Report generated and uploaded.",
                "bucket": bucket_name,
                "key": object_key,
                "userCount": len(users),
            },
        }

    except (ClientError, BotoCoreError) as aws_err:
        error_message = f"GRC Evidence Upload Failed\n\nError Type: AWS Error\nError Details: {str(aws_err)}\nBucket: {bucket_name}\nKey: {object_key}"
        logger.exception("AWS error while generating/uploading IAM users report: %s", str(aws_err))
        
        # Send failure notification to SNS
        try:
            _publish_to_sns(topic_arn, error_message, "GRC Evidence Upload Failed")
            logger.info("Failure notification sent to SNS topic: %s", topic_arn)
        except Exception as sns_err:
            logger.error("Failed to send failure notification to SNS: %s", str(sns_err))
        
        return {"statusCode": 500, "body": {"error": "AWSError", "message": str(aws_err)}}
    except Exception as exc:  # noqa: BLE001 - surface unexpected errors
        error_message = f"GRC Evidence Upload Failed\n\nError Type: Unexpected Error\nError Details: {str(exc)}\nBucket: {bucket_name}\nKey: {object_key}"
        logger.exception("Unexpected error while generating/uploading IAM users report: %s", str(exc))
        
        # Send failure notification to SNS
        try:
            _publish_to_sns(topic_arn, error_message, "GRC Evidence Upload Failed")
            logger.info("Failure notification sent to SNS topic: %s", topic_arn)
        except Exception as sns_err:
            logger.error("Failed to send failure notification to SNS: %s", str(sns_err))
        
        return {"statusCode": 500, "body": {"error": "UnexpectedError", "message": str(exc)}}


