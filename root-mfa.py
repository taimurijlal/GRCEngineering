import boto3

def check_root_mfa():
    # Create a connection to the IAM service
    iam = boto3.client('iam')

    print("🔍 Checking if the AWS root account has MFA enabled...\n")

    # Get account summary from IAM
    summary = iam.get_account_summary()['SummaryMap']

    # This key tells us if root MFA is active
    root_mfa_enabled = summary.get('AccountMFAEnabled', 0)

    # Display results
    if root_mfa_enabled == 1:
        print("✅ Root account has MFA enabled. You’re compliant and secure.")
    else:
        print("⚠️ Root account does NOT have MFA enabled!")
        print("➡️ Immediate action required: Enable MFA on your root user.")
        print("➡️ In AWS Console, go to IAM → Dashboard → Activate MFA on root account.")

if __name__ == "__main__":
    check_root_mfa()
