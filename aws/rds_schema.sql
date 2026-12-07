-- Amazon RDS (MySQL 8.0) Schema for Smart Contract Farming Through AWS Cloud
CREATE DATABASE IF NOT EXISTS smart_contract_farming
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE smart_contract_farming;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    role ENUM('farmer', 'buyer') NOT NULL,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(160) NOT NULL UNIQUE,
    phone VARCHAR(30) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    organization_or_farm VARCHAR(180) NOT NULL,
    location VARCHAR(180) NOT NULL,
    farm_size_or_type VARCHAR(180) DEFAULT '',
    upi_or_bank VARCHAR(140) DEFAULT '',
    created_at VARCHAR(40) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS crops (
    id INT AUTO_INCREMENT PRIMARY KEY,
    crop_code VARCHAR(40) NOT NULL UNIQUE,
    farmer_id INT NOT NULL,
    crop_name VARCHAR(120) NOT NULL,
    variety VARCHAR(120) DEFAULT '',
    sowing_date VARCHAR(20) NOT NULL,
    harvesting_date VARCHAR(20) NOT NULL,
    expected_rate DOUBLE NOT NULL,
    expected_quantity DOUBLE NOT NULL,
    expected_advance DOUBLE NOT NULL,
    price_confirmation ENUM('Fixed', 'Negotiable') NOT NULL,
    location_name VARCHAR(180) NOT NULL,
    latitude DOUBLE NOT NULL,
    longitude DOUBLE NOT NULL,
    other_info TEXT,
    status ENUM('Open', 'Contracted', 'Harvested') NOT NULL DEFAULT 'Open',
    created_at VARCHAR(40) NOT NULL,
    FOREIGN KEY (farmer_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS contracts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    contract_code VARCHAR(40) NOT NULL UNIQUE,
    crop_id INT NOT NULL,
    farmer_id INT NOT NULL,
    buyer_id INT NOT NULL,
    contract_model VARCHAR(50) NOT NULL DEFAULT 'fixed_price',
    offered_rate DOUBLE NOT NULL,
    requested_quantity DOUBLE NOT NULL,
    offered_advance DOUBLE NOT NULL,
    total_value DOUBLE NOT NULL,
    compatibility_score DOUBLE NOT NULL,
    buyer_notes TEXT,
    farmer_response_notes TEXT,
    status ENUM('Pending', 'Accepted', 'Rejected') NOT NULL DEFAULT 'Pending',
    contract_hash VARCHAR(100) NOT NULL,
    s3_uri VARCHAR(255) DEFAULT '',
    created_at VARCHAR(40) NOT NULL,
    updated_at VARCHAR(40) NOT NULL,
    FOREIGN KEY (crop_id) REFERENCES crops(id) ON DELETE CASCADE,
    FOREIGN KEY (farmer_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (buyer_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS transaction_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    operation VARCHAR(100) NOT NULL,
    actor_role VARCHAR(30) NOT NULL,
    latency_ms DOUBLE NOT NULL,
    aws_node VARCHAR(80) NOT NULL,
    details VARCHAR(255) DEFAULT '',
    created_at VARCHAR(40) NOT NULL
) ENGINE=InnoDB;
