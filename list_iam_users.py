import os
from datetime import datetime, timezone

import boto3
from botocore.exceptions import BotoCoreError, ClientError


def format_datetime(dt):
    if not dt:
        return ""
    # Ensure timezone-aware in UTC, then ISO format
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.isoformat()


def list_iam_users():
    print("Initializing IAM client...")
    iam = boto3.client("iam")

    paginator = iam.get_paginator("list_users")
    page_iterator = paginator.paginate()

    users = []
    total_count = 0
    print("Fetching IAM users (this may take a moment)...")
    try:
        for page in page_iterator:
            page_users = page.get("Users", [])
            users.extend(page_users)
            total_count += len(page_users)
            print(f"Collected {total_count} users so far...")
    except (ClientError, BotoCoreError) as e:
        print(f"Error fetching IAM users: {e}")
        raise

    print(f"Total IAM users collected: {len(users)}")
    return users


def write_report(users, output_path):
    print(f"Writing report to {output_path}...")
    lines = []
    lines.append("IAM Users Report")
    lines.append("================")
    lines.append("")
    if not users:
        lines.append("No IAM users found.")
    else:
        for idx, user in enumerate(users, start=1):
            username = user.get("UserName", "")
            arn = user.get("Arn", "")
            created = format_datetime(user.get("CreateDate"))
            lines.append(f"{idx}. User Name: {username}")
            lines.append(f"   ARN: {arn}")
            lines.append(f"   Created: {created}")
            lines.append("")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("Report written successfully.")


def upload_to_s3(file_path, bucket_name, object_key=None):
    if not object_key:
        object_key = os.path.basename(file_path)

    print(f"Preparing to upload {file_path} to s3://{bucket_name}/{object_key} ...")
    s3 = boto3.client("s3")
    try:
        s3.head_bucket(Bucket=bucket_name)
    except (ClientError, BotoCoreError) as e:
        print(f"Bucket access check failed for '{bucket_name}': {e}")
        return False

    try:
        s3.upload_file(file_path, bucket_name, object_key)
        print(f"Upload succeeded: s3://{bucket_name}/{object_key}")
        return True
    except (ClientError, BotoCoreError) as e:
        print(f"Upload failed: {e}")
        return False


def main():
    try:
        users = list_iam_users()
        script_dir = os.path.dirname(os.path.abspath(__file__))
        output_file = os.path.join(script_dir, "iam_users_report.txt")
        write_report(users, output_file)

        bucket = input("Enter S3 bucket name to upload the report (leave blank to skip): ").strip()
        if bucket:
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            object_key = f"reports/{timestamp}/iam_users_report.txt"
            print(f"Using timestamped S3 key: {object_key}")
            success = upload_to_s3(output_file, bucket, object_key)
            if success:
                print("Report upload confirmed: SUCCESS")
            else:
                print("Report upload confirmed: FAILURE")
        else:
            print("No bucket provided. Skipping upload.")

        print("Done.")
    except Exception:
        # Error already printed in called functions; exit with non-zero code for shells
        raise


if __name__ == "__main__":
    main()


