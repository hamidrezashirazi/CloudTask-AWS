# CloudTask Infrastructure & Security Documentation

## 1. Amazon Cognito Setup
- **User Pool Name:** `cloudtask-user-pool`
- **Sign-in Option:** Email
- **App Client Name:** `cloudtask-app` (Public Client / Single-Page Application)
- **MFA:** Disabled (Academic Scope)

## 2. Identity and Access Management (IAM)
- **Lambda Execution Roles:** Assigned `AmazonDynamoDBFullAccess` and CloudWatch Logs policy.
- **Security Principle:** Least Privilege Access Policy.

## 3. Cost & Compliance Monitoring
- **AWS Budget Limit:** $0.01 USD alert threshold for active cost monitoring.
