# Smart Contract Farming Through AWS Cloud

A full-stack **Smart Contract Farming** web application connecting **Farmers** and **Agricultural Buyers** before cultivation begins. Built with a bidirectional requirement matching engine, interactive farm GPS mapping, smart contract generation, and **AWS Cloud (RDS MySQL + S3)** integration.

## Key Features

- **Dual-Role Portals**: Separate, tailored workflows for **Farmers** and **Buyers** with secure authentication and profile management.
- **Farmer Operations**:
  - **Add / Edit / View Crops**: Crop ID, variety, sowing & harvesting dates, expected rate (₹/quintal), quantity, advance, Fixed vs. Negotiable pricing, and an **interactive GPS map picker**.
  - **Buyer Interests & Smart Contracts**: Review incoming buyer proposals with live **Bidirectional Compatibility Score** and **Profit/Loss Analysis**, then Accept or Reject with one click.
- **Buyer Operations**:
  - **Crop Marketplace**: Search and filter available crops by name, location, and price type, with both **Card Grid** and **Interactive Map View**.
  - **Show Interest & Contract Farm**: Propose Fixed-Price, Production Management, or Input Supply contracts with real-time compatibility and margin calculation.
  - **Check Status & Print Certificate**: Track Pending/Accepted/Rejected contracts and print/save official **Smart Contract Certificates** with SHA-256 hashes.
- **AWS Cloud Integration**:
  - Works **out-of-the-box locally** with zero setup using SQLite (`smart_farming.db`, auto-seeded with Maharashtra crop & demo data).
  - Switch seamlessly to **Amazon RDS (MySQL 8.0)** and **Amazon S3** contract archival via `.env` (`DB_MODE=aws_rds`).
  - Includes `aws/cloudformation-template.yaml`, `aws/rds_schema.sql`, `Dockerfile`, and `docker-compose.yml`.

## Quick Start (Local)

1. **Install dependencies** (Python 3.10+):
   ```bash
   pip install -r requirements.txt
   ```
2. **Run the application**:
   ```bash
   python run.py
   ```
3. Open **http://127.0.0.1:8000** in your browser.
   - **1-Click Demo Accounts**:
     - Farmer: `farmer@demo.in` / `farmer123`
     - Buyer: `buyer@demo.in` / `buyer123`
   - **Swagger API Docs**: `http://127.0.0.1:8000/docs`

## Deploying on AWS Cloud

1. Provision Amazon RDS (MySQL) and Amazon S3 using `aws/cloudformation-template.yaml`.
2. Run `aws/rds_schema.sql` on your RDS instance.
3. Copy `.env.example` to `.env`, set `DB_MODE=aws_rds`, and fill in `AWS_RDS_*` and `AWS_S3_BUCKET` credentials.
4. Deploy with `python run.py` or `docker-compose up --build -d` on AWS EC2 / ECS.

## Project Documentation (`docs/`)

All official academic & research documentation is included in the `docs/` directory:

- `1_Synopsis_Contract_Farming.docx` — Project Synopsis
- `2_PPT_Contract_Farming.ppt` — Initial Contract Farming Presentation
- `3_Project_Proposal_Contract_Farming.docx` — Project Proposal
- `4_5th_Sem_Report_Contract_Farming.docx` — 5th Semester Project Report
- `5_Smart_Contract_Farming_Final_Report.docx` — 6th Semester Final Project Report
- `6_6th_Sem_Presentation_Smart_Contract_Farming.ppt` — 6th Semester Final Presentation
- `IJSREM_Smart_Contract_Farming_AWS_Paper.pdf` — Published IJSREM Research Paper (PDF)
- `IJSREM_Smart_Contract_Farming_AWS_Paper.docx` — Published IJSREM Research Paper (DOCX)
