import json
import logging
from datetime import datetime, timezone
from typing import Dict, List, Any, Tuple

import boto3
from botocore.exceptions import ClientError

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)


# Create S3 client outside handler for connection reuse (Lambda best practice)
s3_client = boto3.client("s3")
config_client = boto3.client("config")


def list_all_s3_buckets() -> List[str]:
    """List all S3 buckets in the account.
    
    Returns:
        List of bucket names
    """
    buckets = []
    try:
        response = s3_client.list_buckets()
        buckets = [bucket["Name"] for bucket in response.get("Buckets", [])]
        logger.info("Found %d S3 buckets", len(buckets))
    except ClientError as e:
        logger.error("Error listing S3 buckets: %s", str(e))
        raise
    
    return buckets


def get_bucket_tags(bucket_name: str) -> Dict[str, str]:
    """Retrieve tags for an S3 bucket.
    
    Args:
        bucket_name: Name of the S3 bucket
        
    Returns:
        Dictionary of tag key-value pairs, empty dict if no tags or error
    """
    try:
        response = s3_client.get_bucket_tagging(Bucket=bucket_name)
        # Convert list of tags to dictionary
        tags = {tag["Key"]: tag["Value"] for tag in response.get("TagSet", [])}
        return tags
    except ClientError as e:
        # If bucket has no tags, get_bucket_tagging raises NoSuchTagSet error
        error_code = e.response.get("Error", {}).get("Code", "")
        if error_code == "NoSuchTagSet":
            logger.debug("Bucket %s has no tags", bucket_name)
            return {}
        logger.warning("Error getting tags for bucket %s: %s", bucket_name, str(e))
        return {}


def get_public_access_block(bucket_name: str) -> Dict[str, bool]:
    """Get public access block settings for an S3 bucket.
    
    Args:
        bucket_name: Name of the S3 bucket
        
    Returns:
        Dictionary with keys: BlockPublicAcls, BlockPublicPolicy, IgnorePublicAcls, RestrictPublicBuckets
        All values default to False if public access block is not configured
    """
    default_settings = {
        "BlockPublicAcls": False,
        "BlockPublicPolicy": False,
        "IgnorePublicAcls": False,
        "RestrictPublicBuckets": False,
    }
    
    try:
        response = s3_client.get_public_access_block(Bucket=bucket_name)
        config = response.get("PublicAccessBlockConfiguration", {})
        
        return {
            "BlockPublicAcls": config.get("BlockPublicAcls", False),
            "BlockPublicPolicy": config.get("BlockPublicPolicy", False),
            "IgnorePublicAcls": config.get("IgnorePublicAcls", False),
            "RestrictPublicBuckets": config.get("RestrictPublicBuckets", False),
        }
    except ClientError as e:
        # If public access block is not configured, get_public_access_block raises NoSuchPublicAccessBlockConfiguration
        error_code = e.response.get("Error", {}).get("Code", "")
        if error_code == "NoSuchPublicAccessBlockConfiguration":
            logger.debug("Bucket %s does not have public access block configured", bucket_name)
            return default_settings
        logger.warning("Error getting public access block for bucket %s: %s", bucket_name, str(e))
        return default_settings


def is_bucket_compliant(bucket_name: str) -> Tuple[bool, str]:
    """Evaluate if an S3 bucket is compliant with the rule requirements.
    
    Compliance requires:
    1. Bucket must have a tag with key 'Owner'
    2. All public access block settings must be True
    
    Args:
        bucket_name: Name of the S3 bucket
        
    Returns:
        Tuple of (is_compliant: bool, annotation: str)
    """
    # Check for Owner tag
    tags = get_bucket_tags(bucket_name)
    has_owner_tag = "Owner" in tags
    
    # Check public access block settings
    public_access_block = get_public_access_block(bucket_name)
    all_blocks_enabled = (
        public_access_block["BlockPublicAcls"]
        and public_access_block["BlockPublicPolicy"]
        and public_access_block["IgnorePublicAcls"]
        and public_access_block["RestrictPublicBuckets"]
    )
    
    # Build annotation with specific reasons for non-compliance
    issues = []
    if not has_owner_tag:
        issues.append("missing 'Owner' tag")
    if not all_blocks_enabled:
        disabled_blocks = [
            key for key, value in public_access_block.items() if not value
        ]
        issues.append(f"public access blocks not fully enabled: {', '.join(disabled_blocks)}")
    
    is_compliant = has_owner_tag and all_blocks_enabled
    annotation = (
        "Bucket is compliant. Has 'Owner' tag and all public access blocks are enabled."
        if is_compliant
        else f"Bucket is non-compliant: {', '.join(issues)}."
    )
    
    return is_compliant, annotation


def evaluate_bucket(bucket_name: str) -> Dict[str, Any]:
    """Create an AWS Config evaluation for a single S3 bucket.
    
    Args:
        bucket_name: Name of the S3 bucket
        
    Returns:
        Dictionary in AWS Config evaluation format
    """
    is_compliant, annotation = is_bucket_compliant(bucket_name)
    
    # Get current timestamp for ordering
    timestamp = datetime.now(timezone.utc)
    
    evaluation = {
        "ComplianceResourceType": "AWS::S3::Bucket",
        "ComplianceResourceId": bucket_name,
        "ComplianceType": "COMPLIANT" if is_compliant else "NON_COMPLIANT",
        "Annotation": annotation,
        "OrderingTimestamp": timestamp,
    }
    
    return evaluation


def evaluate_all_buckets() -> List[Dict[str, Any]]:
    """Evaluate all S3 buckets in the account.
    
    Returns:
        List of evaluation dictionaries in AWS Config format
    """
    evaluations = []
    buckets = list_all_s3_buckets()
    
    for bucket_name in buckets:
        try:
            evaluation = evaluate_bucket(bucket_name)
            evaluations.append(evaluation)
            logger.info(
                "Bucket %s: %s",
                bucket_name,
                evaluation["ComplianceType"]
            )
        except Exception as e:
            logger.error("Error evaluating bucket %s: %s", bucket_name, str(e))
            # Create a non-compliant evaluation for buckets that failed evaluation
            evaluations.append({
                "ComplianceResourceType": "AWS::S3::Bucket",
                "ComplianceResourceId": bucket_name,
                "ComplianceType": "NON_COMPLIANT",
                "Annotation": f"Error during evaluation: {str(e)}",
                "OrderingTimestamp": datetime.now(timezone.utc),
            })
    
    return evaluations


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """AWS Lambda handler for AWS Config custom rule.
    
    This function evaluates all S3 buckets for compliance with:
    - Presence of 'Owner' tag
    - Full public access blocking enabled
    
    Args:
        event: AWS Config invocation event
        context: Lambda context object
        
    Returns:
        Dictionary containing evaluations in AWS Config format
    """
    logger.info("Received event: %s", json.dumps(event))
    
    try:
        # Determine the invocation type
        invoking_event = json.loads(event.get("invokingEvent", "{}"))
        event_type = invoking_event.get("messageType", "")
        
        result_token = event.get("resultToken", "")
        
        # Evaluate all S3 buckets
        evaluations = evaluate_all_buckets()
        
        # Put evaluations to AWS Config
        if result_token and result_token != "TEST_MODE":
            # Put evaluations in batches if needed (AWS Config has limits)
            # AWS Config allows up to 100 evaluations per put_evaluations call
            batch_size = 100
            for i in range(0, len(evaluations), batch_size):
                batch = evaluations[i:i + batch_size]
                config_client.put_evaluations(
                    Evaluations=batch,
                    ResultToken=result_token
                )
                logger.info("Submitted %d evaluations to AWS Config", len(batch))
        else:
            logger.info("TEST_MODE: Would submit %d evaluations", len(evaluations))
        
        # Return success response
        compliant_count = sum(1 for e in evaluations if e["ComplianceType"] == "COMPLIANT")
        non_compliant_count = len(evaluations) - compliant_count
        
        response = {
            "statusCode": 200,
            "evaluationsCount": len(evaluations),
            "compliantCount": compliant_count,
            "nonCompliantCount": non_compliant_count,
        }
        
        logger.info(
            "Evaluation complete: %d total, %d compliant, %d non-compliant",
            len(evaluations),
            compliant_count,
            non_compliant_count
        )
        
        return response
        
    except Exception as e:
        logger.exception("Error in lambda_handler: %s", str(e))
        # Return error response (AWS Config will handle retries)
        return {
            "statusCode": 500,
            "error": str(e),
        }

