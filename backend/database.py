"""
Database layer for Smart Contract Farming Through AWS Cloud.
Supports local SQLite out-of-the-box and Amazon RDS (MySQL) via DB_MODE=aws_rds.
"""

import hashlib
import os
import secrets
import sqlite3
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_SQLITE_PATH = str(BASE_DIR / "smart_farming.db")


def hash_password(password: str, salt: str = None) -> str:
    if salt is None:
        salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return f"{salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, hex_dk = stored_hash.split("$", 1)
        check = hash_password(password, salt).split("$", 1)[1]
        return secrets.compare_digest(check, hex_dk)
    except Exception:
        return False


def get_connection():
    db_mode = os.getenv("DB_MODE", "sqlite").lower()
    if db_mode == "aws_rds":
        import pymysql
        return pymysql.connect(
            host=os.getenv("AWS_RDS_HOST"),
            port=int(os.getenv("AWS_RDS_PORT", "3306")),
            user=os.getenv("AWS_RDS_USER"),
            password=os.getenv("AWS_RDS_PASSWORD"),
            database=os.getenv("AWS_RDS_DB", "smart_contract_farming"),
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=True,
        )

    db_path = os.getenv("SQLITE_PATH", DEFAULT_SQLITE_PATH)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    """Create tables if they do not exist and seed initial demo records."""
    db_mode = os.getenv("DB_MODE", "sqlite").lower()
    if db_mode == "aws_rds":
        # RDS tables are provisioned via aws/rds_schema.sql
        return

    conn = get_connection()
    cur = conn.cursor()

    cur.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        role TEXT NOT NULL CHECK(role IN ('farmer', 'buyer')),
        full_name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        phone TEXT NOT NULL,
        password_hash TEXT NOT NULL,
        organization_or_farm TEXT NOT NULL,
        location TEXT NOT NULL,
        farm_size_or_type TEXT DEFAULT '',
        upi_or_bank TEXT DEFAULT '',
        created_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS crops (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        crop_code TEXT NOT NULL UNIQUE,
        farmer_id INTEGER NOT NULL,
        crop_name TEXT NOT NULL,
        variety TEXT DEFAULT '',
        sowing_date TEXT NOT NULL,
        harvesting_date TEXT NOT NULL,
        expected_rate REAL NOT NULL,
        expected_quantity REAL NOT NULL,
        expected_advance REAL NOT NULL,
        price_confirmation TEXT NOT NULL CHECK(price_confirmation IN ('Fixed', 'Negotiable')),
        location_name TEXT NOT NULL,
        latitude REAL NOT NULL,
        longitude REAL NOT NULL,
        other_info TEXT DEFAULT '',
        status TEXT NOT NULL DEFAULT 'Open' CHECK(status IN ('Open', 'Contracted', 'Harvested')),
        created_at TEXT NOT NULL,
        FOREIGN KEY (farmer_id) REFERENCES users(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS contracts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        contract_code TEXT NOT NULL UNIQUE,
        crop_id INTEGER NOT NULL,
        farmer_id INTEGER NOT NULL,
        buyer_id INTEGER NOT NULL,
        contract_model TEXT NOT NULL DEFAULT 'fixed_price',
        offered_rate REAL NOT NULL,
        requested_quantity REAL NOT NULL,
        offered_advance REAL NOT NULL,
        total_value REAL NOT NULL,
        compatibility_score REAL NOT NULL,
        buyer_notes TEXT DEFAULT '',
        farmer_response_notes TEXT DEFAULT '',
        status TEXT NOT NULL DEFAULT 'Pending' CHECK(status IN ('Pending', 'Accepted', 'Rejected')),
        contract_hash TEXT NOT NULL,
        s3_uri TEXT DEFAULT '',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (crop_id) REFERENCES crops(id) ON DELETE CASCADE,
        FOREIGN KEY (farmer_id) REFERENCES users(id) ON DELETE CASCADE,
        FOREIGN KEY (buyer_id) REFERENCES users(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS transaction_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        operation TEXT NOT NULL,
        actor_role TEXT NOT NULL,
        latency_ms REAL NOT NULL,
        aws_node TEXT NOT NULL,
        details TEXT DEFAULT '',
        created_at TEXT NOT NULL
    );
    """)

    # Seed initial demo data only if users table is empty
    count = cur.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if count == 0:
        now = datetime.utcnow().isoformat()
        farmer_pw = hash_password("farmer123")
        buyer_pw = hash_password("buyer123")

        cur.execute(
            """INSERT INTO users (role, full_name, email, phone, password_hash, organization_or_farm, location, farm_size_or_type, upi_or_bank, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            ("farmer", "Rajesh Patil", "farmer@demo.in", "+91 98230 45120", farmer_pw,
             "Patil Agro Farms", "Niphad, Nashik, Maharashtra", "14 Acres • Drip Irrigated", "rajeshpatil@okaxis", now)
        )
        farmer1_id = cur.lastrowid

        cur.execute(
            """INSERT INTO users (role, full_name, email, phone, password_hash, organization_or_farm, location, farm_size_or_type, upi_or_bank, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            ("farmer", "Sunita Deshmukh", "sunita@demo.in", "+91 97654 11209", farmer_pw,
             "Pravara Green Fields", "Loni, Ahilyanagar, Maharashtra", "9.5 Acres • Organic Certified", "sunita.farm@ybl", now)
        )
        farmer2_id = cur.lastrowid

        cur.execute(
            """INSERT INTO users (role, full_name, email, phone, password_hash, organization_or_farm, location, farm_size_or_type, upi_or_bank, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            ("buyer", "Sahyadri Agro Processors", "buyer@demo.in", "+91 98811 22340", buyer_pw,
             "Sahyadri Agro Processing Pvt. Ltd.", "Pune, Maharashtra", "Food Processing & Export", "sahyadri@icici", now)
        )
        buyer1_id = cur.lastrowid

        cur.execute(
            """INSERT INTO users (role, full_name, email, phone, password_hash, organization_or_farm, location, farm_size_or_type, upi_or_bank, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            ("buyer", "Deccan Grain & Mills", "deccan@demo.in", "+91 99220 77815", buyer_pw,
             "Deccan Grain & Mills LLP", "Mumbai, Maharashtra", "Wholesale Commodity Buyer", "deccanmills@hdfcbank", now)
        )
        buyer2_id = cur.lastrowid

        sample_crops = [
            ("CRP-101", farmer1_id, "Red Onion (N-53)", "Nashik Red N-53", "2026-10-15", "2027-02-20",
             2450.0, 120.0, 45000.0, "Fixed", "Niphad, Nashik", 20.0750, 74.1045,
             "Cured & graded Grade-A bulbs, drip irrigation, zero chemical residue.", "Open", now),
            ("CRP-102", farmer1_id, "Indrayani Rice", "Indrayani Aromatic", "2026-07-05", "2026-11-18",
             4200.0, 85.0, 60000.0, "Negotiable", "Talegaon Dabhade, Pune", 18.7376, 73.6747,
             "High-aroma paddy, moisture < 13%, ready for milling contract.", "Open", now),
            ("CRP-103", farmer2_id, "Sugarcane (Co-86032)", "Co-86032 High Sucrose", "2026-09-01", "2027-03-15",
             3350.0, 300.0, 120000.0, "Fixed", "Loni, Ahilyanagar", 19.5772, 74.4744,
             "Brix > 20%, organic compost treated, direct factory transport available.", "Contracted", now),
            ("CRP-104", farmer2_id, "Soybean (JS-335)", "JS-335 Yellow", "2026-06-25", "2026-10-28",
             4850.0, 65.0, 35000.0, "Negotiable", "Rahata, Ahilyanagar", 19.7186, 74.4820,
             "High protein oilseed grade, clean-winnowed.", "Open", now),
            ("CRP-105", farmer1_id, "Roma Tomato", "Hybrid Vaishali", "2026-11-10", "2027-02-05",
             1950.0, 95.0, 30000.0, "Fixed", "Sinnar, Nashik", 19.8450, 73.9980,
             "Processing-grade firm tomatoes ideal for puree & ketchup plants.", "Open", now),
            ("CRP-106", farmer2_id, "Lokwan Wheat", "Sharbati Lokwan", "2026-11-20", "2027-03-25",
             3100.0, 110.0, 50000.0, "Negotiable", "Sangamner, Ahilyanagar", 19.5678, 74.2115,
             "Golden bold grain, irrigated with solar pump.", "Open", now),
        ]

        cur.executemany(
            """INSERT INTO crops (crop_code, farmer_id, crop_name, variety, sowing_date, harvesting_date,
               expected_rate, expected_quantity, expected_advance, price_confirmation, location_name,
               latitude, longitude, other_info, status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            sample_crops
        )

        # Seed sample contracts
        sample_contracts = [
            ("SCF-2026-0001", 1, farmer1_id, buyer1_id, "fixed_price", 2480.0, 100.0, 45000.0,
             248000.0, 96.4, "Confirmed fixed-price export order for 100 quintals. Advance ready on signing.",
             "", "Pending", "0x8a4f92c1b7e305d2f1a8c904e71b3d2290a54f8c1d2e3b4a5c6d7e8f9a0b1c2d",
             "s3://smart-contract-farming-contracts/contracts/2026/12/SCF-2026-0001.json", now, now),
            ("SCF-2026-0002", 3, farmer2_id, buyer1_id, "production_management", 3350.0, 300.0, 120000.0,
             1005000.0, 98.5, "Full 300 MT/qtl harvest commitment with 3 agronomist visits included.",
             "Accepted! Looking forward to agronomist visit next week.", "Accepted",
             "0x3c9e11a7d4f28801b6c5e2a940f78d112233445566778899aabbccddeeff0011",
             "s3://smart-contract-farming-contracts/contracts/2026/12/SCF-2026-0002.json", now, now),
            ("SCF-2026-0003", 2, farmer1_id, buyer2_id, "input_supply", 4100.0, 80.0, 55000.0,
             328000.0, 88.2, "Offering certified seed & fertilizer kit + ₹55,000 advance.",
             "", "Pending", "0x7f1d09e2c4a833b5d6e7f8a9b0c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9",
             "s3://smart-contract-farming-contracts/contracts/2026/12/SCF-2026-0003.json", now, now),
        ]

        cur.executemany(
            """INSERT INTO contracts (contract_code, crop_id, farmer_id, buyer_id, contract_model,
               offered_rate, requested_quantity, offered_advance, total_value, compatibility_score,
               buyer_notes, farmer_response_notes, status, contract_hash, s3_uri, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            sample_contracts
        )

        # Seed AWS transaction logs for scalability graph
        sample_logs = [
            ("Farmer Registration", "farmer", 12.4, "Amazon RDS (MySQL)", "Stored farmer profile", now),
            ("Crop Listing + GPS", "farmer", 15.8, "Amazon RDS (MySQL)", "Indexed CRP-101 in Nashik", now),
            ("Bidirectional Analysis", "system", 8.6, "AWS EC2 / FastAPI", "Evaluated 6 crop-buyer pairs", now),
            ("Smart Contract Proposal", "buyer", 18.2, "Amazon RDS + S3", "Created SCF-2026-0001", now),
            ("Contract Acceptance + Hash", "farmer", 21.5, "Amazon RDS + S3", "Archived SCF-2026-0002", now),
        ]
        cur.executemany(
            """INSERT INTO transaction_logs (operation, actor_role, latency_ms, aws_node, details, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            sample_logs
        )

    conn.commit()
    conn.close()
