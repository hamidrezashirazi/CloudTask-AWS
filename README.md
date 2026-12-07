# CloudTask: Secure Serverless Task & File Management Web App on AWS

## Project Overview
CloudTask is a cloud-native, serverless web application built on Amazon Web Services (AWS). It allows users to securely manage daily tasks, organize to-do items, and attach document files. The project is designed with a strong focus on cloud security, zero server management, high availability, and adherence to the principle of least privilege.

---

## Group Information
* **Course:** CPSC 454 — Cloud Computing & Security
* **Institution:** California State University, Fullerton (CSUF)
* **Instructor:** Prof. Mutalip Kurban

### Team Members
* **Hamidreza Shirazi** — `hshirazi1@csu.fullerton.edu`
* **Joseph Villacorte** — `jvillacorte0@csu.fullerton.edu`
* **Dylan Nguyen** — `tvnguyen@csu.fullerton.edu`
* **Kosoknarith Mey** — `kosoknarith@csu.fullerton.edu`
* **Citlali Cortes Garcia** — `ccortesga0308@csu.fullerton.edu`

---

## High-Level Architecture
CloudTask utilizes a fully serverless architecture on AWS:

1. **Frontend:** Single-page web app written in TypeScript (built with Vite), hosted on **Amazon S3** and distributed globally via **Amazon CloudFront**.
2. **Authentication:** **Amazon Cognito** handles user sign-up, secure login, and JWT token issuance.
3. **API Layer:** **Amazon API Gateway** (HTTP APIs) routes incoming HTTPS requests and validates Cognito JWT tokens.
4. **Compute (Backend):** **AWS Lambda** (Python 3.14) executes business logic for task management and file operations.
5. **Database:** **Amazon DynamoDB** (NoSQL) stores user task metadata and application records.
6. **File Storage:** **Amazon S3** provides secure storage for uploaded document attachments. Files are served back to users through a separate CloudFront distribution that reaches the bucket using an origin access control (OAC), so the bucket is not public.
7. **Security & Governance:**
   * **AWS WAF:** A protection pack (web ACL) is attached to both CloudFront distributions (the web app and the file attachments). It uses the AWS managed Core rule set, the AWS managed Known bad inputs rule group, and a rate-based rule, with actions set to Block. It was configured in the AWS console.
   * **Encryption:** Data at rest uses AWS default encryption (S3 default encryption and DynamoDB default encryption). Data in transit uses HTTPS/TLS. Customer-managed AWS KMS keys are not configured in the SAM templates.
   * **IAM Roles & Policies:** Each Lambda function gets its own execution role with scoped policies defined in the SAM templates.
   * **AWS CloudTrail:** Logs and audits API activity. The trail was set up in the AWS console.

---

## Technology Stack
* **Frontend:** TypeScript (Vite), HTML5, CSS3
* **Backend:** Python 3.14 (AWS Lambda)
* **Infrastructure as Code (IaC):** AWS SAM (CloudFormation)
* **Cloud Provider:** Amazon Web Services (AWS)
* **Version Control:** Git & GitHub

---

## Project Milestones
* **Phase 1 (Week 3):** Proposal Submission & Repository Setup
* **Week 5:** Cognito User Auth & Basic React Frontend Integration
* **Week 7:** Lambda CRUD Functions & DynamoDB API Gateway Setup
* **Phase 2 (Week 9):** Full App with S3 File Uploads & Demo Video
* **Phase 3 (Week 15):** Final Report & Live Class Presentation

---

## Project Security Governance

- **User Authentication & Identity:** Set up and configured an **Amazon Cognito User Pool** (`UserPool-todo-houessou-com`, created by the SAM stack) and App Client for single-page application (SPA) integration.
- **Access Control & IAM Policies:** Defined **IAM execution roles** for the Lambda functions through scoped SAM policies, following least-privilege standards for AWS resources.
- **KMS & Data Encryption Strategy:** Defined security protocols and a KMS encryption strategy for at-rest data protection. Customer-managed KMS keys are not yet applied in the deployed SAM templates; the services currently use AWS default encryption.
- **Cost Governance:** Configured **AWS Budgets** ($0.01 threshold) to ensure zero-cost compliance and resource monitoring.
- **Repository & Project Setup:** Established initial repository structure, architecture guidelines, and academic project compliance.


