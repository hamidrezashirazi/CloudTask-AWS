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

1. **Frontend:** React SPA hosted on **Amazon S3** and distributed globally via **Amazon CloudFront**.
2. **Authentication:** **Amazon Cognito** handles user sign-up, secure login, and JWT token issuance.
3. **API Layer:** **Amazon API Gateway** routes incoming HTTPS requests and validates Cognito JWT tokens.
4. **Compute (Backend):** **AWS Lambda** (Python 3.12) executes business logic for task management and file operations.
5. **Database:** **Amazon DynamoDB** (NoSQL) stores user task metadata and application records.
6. **File Storage:** **Amazon S3** provides secure storage for uploaded document attachments.
7. **Security & Governance:**
   * **AWS WAF:** Protects API endpoints against common web exploits.
   * **AWS KMS:** Encrypts data at rest (DynamoDB & S3) and in transit.
   * **IAM Roles & Policies:** Enforces strict least-privilege access across all AWS resources.
   * **AWS CloudTrail:** Logs and audits API activity.

---

## Technology Stack
* **Frontend:** React, HTML5, CSS3
* **Backend:** Python 3.12 (AWS Lambda)
* **Infrastructure as Code (IaC):** AWS SAM / Terraform
* **Cloud Provider:** Amazon Web Services (AWS)
* **Version Control:** Git & GitHub

---

## Project Milestones
* **Phase 1 (Week 3):** Proposal Submission & Repository Setup
* **Week 5:** Cognito User Auth & Basic React Frontend Integration
* **Week 7:** Lambda CRUD Functions & DynamoDB API Gateway Setup
* **Phase 2 (Week 9):** Full App with S3 File Uploads & Demo Video
* **Phase 3 (Week 15):** Final Report & Live Class Presentation

* ---

## Project Security Governance

- **User Authentication & Identity:** Set up and configured **Amazon Cognito User Pool** (`cloudtask-user-pool`) and App Client for single-page application (SPA) integration.
- **Access Control & IAM Policies:** Designed and implemented custom **IAM Execution Roles** ensuring least-privilege security standards for AWS resources.
- **KMS & Data Encryption Strategy:** Defined security protocols and KMS encryption settings for at-rest data protection across AWS services.
- **Cost Governance:** Configured **AWS Budgets** ($0.01 threshold) to ensure zero-cost compliance and resource monitoring.
- **Repository & Project Setup:** Established initial repository structure, architecture guidelines, and academic project compliance.
