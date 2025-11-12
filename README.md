# GRC Demo Project

This project contains AWS Governance, Risk, and Compliance (GRC) automation tools and infrastructure-as-code templates. It demonstrates security best practices, compliance monitoring, and evidence collection for audit frameworks including SOC 2, ISO 27001, PCI DSS, and NIST CSF.

## Project Overview

This repository includes:
- **AWS Config custom rules** for compliance monitoring
- **Lambda functions** for automated evidence collection and reporting
- **CloudFormation templates** for secure infrastructure deployment
- **Compliance pack definitions** for automated audit checks
- **Utility scripts** for security validation

---

## Files Description

### 1. `custom-config-rule.py`
**Type:** AWS Lambda Function (Python)  
**Purpose:** Custom AWS Config rule that evaluates S3 bucket compliance

**Functionality:**
- Evaluates all S3 buckets in the AWS account
- Checks for two compliance requirements:
  1. Presence of an "Owner" tag on each bucket
  2. All public access block settings enabled (BlockPublicAcls, BlockPublicPolicy, IgnorePublicAcls, RestrictPublicBuckets)
- Returns compliance evaluations in AWS Config format
- Handles batch processing for accounts with many buckets (up to 100 evaluations per batch)

**Use Case:** Automated compliance checking for S3 bucket security and tagging requirements.

---

### 2. `lambda_iam_users.py`
**Type:** AWS Lambda Function (Python)  
**Purpose:** Automated IAM user inventory and evidence collection

**Functionality:**
- Lists all IAM users in the account (with pagination support)
- Generates a timestamped report with user details (UserName, ARN, CreateDate)
- Uploads the report to S3 in a date-organized structure: `evidence/YYYY-MM-DD/iam_users_report_HHMMSS.txt`
- Sends success/failure notifications via SNS
- Configurable via environment variables:
  - `S3_BUCKET_NAME` (default: `grc-engineer-buckets`)
  - `SNS_TOPIC_ARN` (default: `arn:aws:sns:us-east-1:749715478421:GRCTop1`)

**Use Case:** Regular automated collection of IAM user inventory for audit evidence and compliance reporting.

---

### 3. `list_iam_users.py`
**Type:** Standalone Python Script  
**Purpose:** Interactive script to list IAM users and optionally upload to S3

**Functionality:**
- Lists all IAM users with pagination
- Generates a formatted report file locally (`iam_users_report.txt`)
- Prompts user for S3 bucket name (optional upload)
- Uploads to S3 with timestamped key: `reports/YYYYMMDD_HHMMSS/iam_users_report.txt`
- Provides progress feedback during execution

**Use Case:** On-demand IAM user inventory collection for manual audits or troubleshooting.

---

### 4. `my-iac-server.yaml`
**Type:** AWS CloudFormation Template  
**Purpose:** Simple EC2 instance template (demonstrates basic/insecure setup)

**Resources Created:**
- EC2 instance (t2.micro, t2.small, t3.micro, or t3.small)
- Security group allowing SSH access from anywhere (0.0.0.0/0)
- Uses latest Amazon Linux 2 AMI

**Security Notes:** This template demonstrates a **non-secure** configuration:
- Public SSH access from any IP address
- No encryption on EBS volumes
- No VPC isolation
- No compliance tagging

**Use Case:** Educational example of what NOT to do in production. Compare with `my-secure-iac.yaml`.

---

### 5. `my-secure-iac.yaml`
**Type:** AWS CloudFormation Template  
**Purpose:** Secure, production-ready EC2 instance with full networking and compliance controls

**Resources Created:**
- VPC with DNS support
- Public subnet with internet gateway
- Route table with default route
- Security group with restricted SSH access (203.0.113.0/24 - corporate CIDR)
- EC2 key pair (auto-generated)
- EC2 instance with:
  - Encrypted EBS volume (gp3, 8GB)
  - Compliance tags (Owner, DataClassification, ComplianceStatus)
  - Restricted network access

**Security Features:**
- ✅ EBS encryption at rest
- ✅ Restricted SSH access (not publicly open)
- ✅ Proper VPC networking
- ✅ Compliance tagging for audit trails
- ✅ Auto-generated key pair

**Compliance Alignment:**
- ISO 27001 A.10.1 (EBS encryption)
- SOC 2 CC6.6 (Restricted network access)
- PCI DSS 3.4 (Data protection)
- ISO 27001 A.8.1 (Asset tagging)

**Use Case:** Production-ready secure EC2 instance deployment with compliance controls.

---

### 6. `my-secure-iac-explain.md`
**Type:** Markdown Documentation  
**Purpose:** Visual explanation comparing insecure vs. secure infrastructure

**Content:**
- ASCII diagrams showing:
  - Default/insecure server setup (risks highlighted)
  - Secure server setup (with compliance controls)
- Compliance framework mappings
- Security control explanations

**Use Case:** Documentation and training material for understanding security best practices.

---

### 7. `myconformancepack.yaml`
**Type:** AWS Config Conformance Pack Template  
**Purpose:** Pre-configured compliance rules for common audit findings

**Config Rules Included:**
1. **CloudTrail Multi-Region Enablement** - Ensures comprehensive audit logging
2. **S3 Bucket Public Read Prohibited** - Prevents public data exposure
3. **S3 Bucket Public Write Prohibited** - Prevents unauthorized data modification
4. **S3 Bucket Access Logging Enabled** - Ensures audit trail for S3 access
5. **EBS Volume Encryption Enabled** - Protects data at rest
6. **IAM Password Policy** - Enforces strong password requirements (14+ chars, complexity, 90-day rotation)
7. **IAM User Unused Credentials Check** - Identifies stale access keys (90-day threshold)
8. **MFA Enabled for IAM Console Access** - Requires multi-factor authentication
9. **Security Group Restricted SSH** - Prevents unrestricted SSH access
10. **Security Group Restricted RDP** - Prevents unrestricted RDP access
11. **Security Group Restricted Database Ports** - Blocks public access to SQL Server (1433) and MySQL (3306)

**Frameworks Covered:**
- SOC 2
- ISO 27001
- PCI DSS
- NIST CSF

**Use Case:** Automated compliance monitoring for the top 10 most common audit findings across major frameworks.

---

### 8. `root-mfa.py`
**Type:** Standalone Python Script  
**Purpose:** Quick check for root account MFA status

**Functionality:**
- Checks if MFA is enabled on the AWS root account
- Provides clear feedback with emoji indicators
- Includes remediation guidance if MFA is not enabled

**Use Case:** Quick security validation script. Root account MFA is a critical security control required by most compliance frameworks.

---

## Getting Started

### Prerequisites
- AWS CLI configured with appropriate credentials
- Python 3.x with boto3 installed
- AWS account with necessary permissions

### Installation

```bash
# Install Python dependencies
pip install boto3

# Configure AWS credentials
aws configure
```

### Usage Examples

#### Run IAM User Inventory Script
```bash
python list_iam_users.py
```

#### Check Root MFA Status
```bash
python root-mfa.py
```

#### Deploy Secure Infrastructure
```bash
aws cloudformation create-stack \
  --stack-name secure-server \
  --template-body file://my-secure-iac.yaml
```

#### Deploy Compliance Pack
```bash
aws configservice put-conformance-pack \
  --conformance-pack-name Top10-Audit-Findings \
  --template-body file://myconformancepack.yaml
```

---

## Compliance Frameworks

This project addresses controls for:
- **SOC 2** (Service Organization Control 2)
- **ISO 27001** (Information Security Management)
- **PCI DSS** (Payment Card Industry Data Security Standard)
- **NIST CSF** (National Institute of Standards and Technology Cybersecurity Framework)

---

## Security Best Practices Demonstrated

1. ✅ **Encryption at Rest** - EBS volume encryption
2. ✅ **Network Segmentation** - VPC and security groups
3. ✅ **Access Control** - Restricted SSH, MFA requirements
4. ✅ **Audit Logging** - CloudTrail, S3 access logging
5. ✅ **Asset Management** - Tagging and inventory
6. ✅ **Compliance Monitoring** - Automated Config rules
7. ✅ **Evidence Collection** - Automated reporting to S3

---

## Notes

- The Lambda functions (`custom-config-rule.py`, `lambda_iam_users.py`) require appropriate IAM roles with permissions for the services they interact with
- S3 bucket names and SNS topic ARNs in `lambda_iam_users.py` should be customized for your environment
- The security group CIDR in `my-secure-iac.yaml` (203.0.113.0/24) should be replaced with your actual corporate network range
- Always review and test CloudFormation templates in a non-production environment first

---

## License

This project is provided as-is for educational and demonstration purposes.

