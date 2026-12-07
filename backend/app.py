"""
Smart Contract Farming Through AWS Cloud — FastAPI Backend & Static Frontend Server.
"""

import base64
import hashlib
import hmac
import json
import os
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.aws_service import aws_service
from backend.database import get_connection, hash_password, init_db, verify_password
from backend.matching_engine import (
    analyze_bidirectional_match,
    generate_contract_code,
    generate_contract_hash,
)

load_dotenv()

APP_SECRET = os.getenv("APP_SECRET", "smart-contract-farming-aws-secret-key")
BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

app = FastAPI(
    title="Smart Contract Farming Through AWS Cloud",
    description="Bidirectional Farmer-Buyer Smart Contract Platform powered by AWS Cloud",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    init_db()


# ---------------------------------------------------------------------------
# Token Helpers (HMAC-SHA256 stateless tokens — zero external JWT dependency)
# ---------------------------------------------------------------------------

def create_token(user_id: int, role: str, email: str) -> str:
    payload = {
        "uid": user_id,
        "role": role,
        "email": email,
        "exp": (datetime.utcnow() + timedelta(days=7)).isoformat(),
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("utf-8").rstrip("=")
    sig = hmac.new(APP_SECRET.encode("utf-8"), b64.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def decode_token(token: str) -> dict:
    try:
        b64, sig = token.split(".", 1)
        expected = hmac.new(APP_SECRET.encode("utf-8"), b64.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            raise ValueError("Invalid signature")
        padded = b64 + "=" * (-len(b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
        if datetime.fromisoformat(payload["exp"]) < datetime.utcnow():
            raise ValueError("Token expired")
        return payload
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired session token")


def get_current_user(authorization: Optional[str] = Header(None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authentication required")
    token = authorization.split(" ", 1)[1].strip()
    claims = decode_token(token)
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (claims["uid"],)).fetchone()
        if not row:
            raise HTTPException(status_code=401, detail="User not found")
        user = dict(row)
        user.pop("password_hash", None)
        return user
    finally:
        conn.close()


def log_transaction(operation: str, actor_role: str, latency_ms: float, aws_node: str, details: str = ""):
    conn = get_connection()
    try:
        conn.execute(
            """INSERT INTO transaction_logs (operation, actor_role, latency_ms, aws_node, details, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (operation, actor_role, round(latency_ms, 2), aws_node, details, datetime.utcnow().isoformat()),
        )
        conn.commit()
    except Exception:
        pass
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Pydantic Schemas
# ---------------------------------------------------------------------------

class RegisterRequest(BaseModel):
    role: str = Field(..., pattern="^(farmer|buyer)$")
    full_name: str = Field(..., min_length=2)
    email: str = Field(..., min_length=4)
    phone: str = Field(..., min_length=6)
    password: str = Field(..., min_length=4)
    organization_or_farm: str = Field(..., min_length=2)
    location: str = Field(..., min_length=2)
    farm_size_or_type: str = ""
    upi_or_bank: str = ""


class LoginRequest(BaseModel):
    email: str
    password: str
    role: Optional[str] = None


class ProfileUpdateRequest(BaseModel):
    full_name: str = Field(..., min_length=2)
    phone: str = Field(..., min_length=6)
    organization_or_farm: str = Field(..., min_length=2)
    location: str = Field(..., min_length=2)
    farm_size_or_type: str = ""
    upi_or_bank: str = ""


class CropCreateRequest(BaseModel):
    crop_code: Optional[str] = None
    crop_name: str = Field(..., min_length=2)
    variety: str = ""
    sowing_date: str
    harvesting_date: str
    expected_rate: float = Field(..., gt=0)
    expected_quantity: float = Field(..., gt=0)
    expected_advance: float = Field(..., ge=0)
    price_confirmation: str = Field(..., pattern="^(Fixed|Negotiable)$")
    location_name: str = Field(..., min_length=2)
    latitude: float = Field(19.7515, ge=-90, le=90)
    longitude: float = Field(75.7139, ge=-180, le=180)
    other_info: str = ""


class AnalyzeRequest(BaseModel):
    farmer_rate: float = Field(..., gt=0)
    farmer_qty: float = Field(..., gt=0)
    farmer_advance: float = Field(..., ge=0)
    price_confirmation: str = "Fixed"
    buyer_rate: float = Field(..., gt=0)
    buyer_qty: float = Field(..., gt=0)
    buyer_advance: float = Field(..., ge=0)
    contract_model: str = "fixed_price"


class ContractProposalRequest(BaseModel):
    crop_id: int
    contract_model: str = "fixed_price"
    offered_rate: float = Field(..., gt=0)
    requested_quantity: float = Field(..., gt=0)
    offered_advance: float = Field(..., ge=0)
    buyer_notes: str = ""


class ContractResponseRequest(BaseModel):
    decision: str = Field(..., pattern="^(Accepted|Rejected)$")
    farmer_response_notes: str = ""


# ---------------------------------------------------------------------------
# Public & AWS Cloud Endpoints
# ---------------------------------------------------------------------------

@app.get("/api/health")
def health_check():
    return {"status": "healthy", "service": "Smart Contract Farming AWS API", "timestamp": datetime.utcnow().isoformat()}


@app.get("/api/stats")
def get_public_stats():
    t0 = time.perf_counter()
    conn = get_connection()
    try:
        crops_count = conn.execute("SELECT COUNT(*) FROM crops").fetchone()[0]
        open_crops = conn.execute("SELECT COUNT(*) FROM crops WHERE status = 'Open'").fetchone()[0]
        farmers_count = conn.execute("SELECT COUNT(*) FROM users WHERE role = 'farmer'").fetchone()[0]
        buyers_count = conn.execute("SELECT COUNT(*) FROM users WHERE role = 'buyer'").fetchone()[0]
        contracts_count = conn.execute("SELECT COUNT(*) FROM contracts").fetchone()[0]
        accepted_count = conn.execute("SELECT COUNT(*) FROM contracts WHERE status = 'Accepted'").fetchone()[0]
        total_value_row = conn.execute("SELECT COALESCE(SUM(total_value), 0) FROM contracts WHERE status = 'Accepted'").fetchone()[0]
        pipeline_value_row = conn.execute("SELECT COALESCE(SUM(total_value), 0) FROM contracts").fetchone()[0]
        avg_match_row = conn.execute("SELECT COALESCE(AVG(compatibility_score), 0) FROM contracts").fetchone()[0]
        latency_ms = (time.perf_counter() - t0) * 1000
        return {
            "total_crops": crops_count,
            "open_crops": open_crops,
            "farmers_count": farmers_count,
            "buyers_count": buyers_count,
            "contracts_count": contracts_count,
            "accepted_contracts": accepted_count,
            "secured_value_inr": round(float(total_value_row), 2),
            "pipeline_value_inr": round(float(pipeline_value_row), 2),
            "avg_compatibility_score": round(float(avg_match_row), 1),
            "query_latency_ms": round(latency_ms, 2),
        }
    finally:
        conn.close()


@app.get("/api/aws/status")
def get_aws_cloud_status():
    t0 = time.perf_counter()
    conn = get_connection()
    try:
        logs = [
            dict(r)
            for r in conn.execute(
                "SELECT id, operation, actor_role, latency_ms, aws_node, details, created_at FROM transaction_logs ORDER BY id DESC LIMIT 15"
            ).fetchall()
        ]
        db_ms = (time.perf_counter() - t0) * 1000
        status = aws_service.get_cloud_status(db_latency_ms=db_ms)
        status["recent_transactions"] = logs
        return status
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Authentication & Profile Endpoints
# ---------------------------------------------------------------------------

@app.post("/api/auth/register")
def register_user(req: RegisterRequest):
    t0 = time.perf_counter()
    conn = get_connection()
    try:
        existing = conn.execute("SELECT id FROM users WHERE LOWER(email) = LOWER(?)", (req.email.strip(),)).fetchone()
        if existing:
            raise HTTPException(status_code=400, detail="An account with this email already exists.")

        now = datetime.utcnow().isoformat()
        pw_hash = hash_password(req.password)
        cur = conn.execute(
            """INSERT INTO users (role, full_name, email, phone, password_hash, organization_or_farm,
               location, farm_size_or_type, upi_or_bank, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                req.role,
                req.full_name.strip(),
                req.email.strip().lower(),
                req.phone.strip(),
                pw_hash,
                req.organization_or_farm.strip(),
                req.location.strip(),
                req.farm_size_or_type.strip(),
                req.upi_or_bank.strip(),
                now,
            ),
        )
        conn.commit()
        user_id = cur.lastrowid
        user = dict(conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())
        user.pop("password_hash", None)
        token = create_token(user_id, user["role"], user["email"])
        log_transaction(
            f"{req.role.title()} Registration",
            req.role,
            (time.perf_counter() - t0) * 1000,
            "Amazon RDS (MySQL)",
            f"Registered {user['full_name']}",
        )
        return {"token": token, "user": user}
    finally:
        conn.close()


@app.post("/api/auth/login")
def login_user(req: LoginRequest):
    t0 = time.perf_counter()
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM users WHERE LOWER(email) = LOWER(?)", (req.email.strip(),)).fetchone()
        if not row or not verify_password(req.password, row["password_hash"]):
            raise HTTPException(status_code=401, detail="Invalid email or password.")
        if req.role and row["role"] != req.role:
            raise HTTPException(
                status_code=403,
                detail=f"This account is registered as a {row['role'].title()}, not a {req.role.title()}.",
            )
        user = dict(row)
        user.pop("password_hash", None)
        token = create_token(user["id"], user["role"], user["email"])
        log_transaction(
            f"{user['role'].title()} Login",
            user["role"],
            (time.perf_counter() - t0) * 1000,
            "AWS EC2 / Auth",
            f"Authenticated {user['email']}",
        )
        return {"token": token, "user": user}
    finally:
        conn.close()


@app.get("/api/auth/me")
def get_me(user: dict = Depends(get_current_user)):
    return {"user": user}


@app.put("/api/auth/profile")
def update_profile(req: ProfileUpdateRequest, user: dict = Depends(get_current_user)):
    t0 = time.perf_counter()
    conn = get_connection()
    try:
        conn.execute(
            """UPDATE users SET full_name = ?, phone = ?, organization_or_farm = ?,
               location = ?, farm_size_or_type = ?, upi_or_bank = ? WHERE id = ?""",
            (
                req.full_name.strip(),
                req.phone.strip(),
                req.organization_or_farm.strip(),
                req.location.strip(),
                req.farm_size_or_type.strip(),
                req.upi_or_bank.strip(),
                user["id"],
            ),
        )
        conn.commit()
        updated = dict(conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone())
        updated.pop("password_hash", None)
        log_transaction(
            "Profile Update",
            user["role"],
            (time.perf_counter() - t0) * 1000,
            "Amazon RDS (MySQL)",
            f"Updated profile for {updated['full_name']}",
        )
        return {"user": updated}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Crop Management Endpoints (Farmer Add/View/Edit + Buyer Browse)
# ---------------------------------------------------------------------------

@app.get("/api/crops")
def list_crops(
    search: Optional[str] = Query(None),
    location: Optional[str] = Query(None),
    price_confirmation: Optional[str] = Query(None),
    sowing_date: Optional[str] = Query(None),
    farmer_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
):
    conn = get_connection()
    try:
        query = """
            SELECT c.*, u.full_name AS farmer_name, u.phone AS farmer_phone,
                   u.organization_or_farm AS farm_name, u.location AS farmer_location
            FROM crops c
            JOIN users u ON c.farmer_id = u.id
            WHERE 1=1
        """
        params = []
        if search:
            query += " AND (LOWER(c.crop_name) LIKE ? OR LOWER(c.variety) LIKE ? OR LOWER(c.crop_code) LIKE ?)"
            s = f"%{search.strip().lower()}%"
            params.extend([s, s, s])
        if location:
            query += " AND LOWER(c.location_name) LIKE ?"
            params.append(f"%{location.strip().lower()}%")
        if price_confirmation and price_confirmation != "All":
            query += " AND c.price_confirmation = ?"
            params.append(price_confirmation)
        if sowing_date:
            query += " AND c.sowing_date >= ?"
            params.append(sowing_date)
        if farmer_id:
            query += " AND c.farmer_id = ?"
            params.append(farmer_id)
        if status and status != "All":
            query += " AND c.status = ?"
            params.append(status)

        query += " ORDER BY c.id DESC"
        rows = [dict(r) for r in conn.execute(query, params).fetchall()]
        return {"crops": rows}
    finally:
        conn.close()


@app.post("/api/crops")
def create_crop(req: CropCreateRequest, user: dict = Depends(get_current_user)):
    if user["role"] != "farmer":
        raise HTTPException(status_code=403, detail="Only farmers can add crop listings.")
    t0 = time.perf_counter()
    conn = get_connection()
    try:
        now = datetime.utcnow().isoformat()
        count = conn.execute("SELECT COUNT(*) FROM crops").fetchone()[0]
        crop_code = (req.crop_code or "").strip() or f"CRP-{101 + count + int(time.time()) % 1000}"

        # Ensure unique crop_code
        if conn.execute("SELECT id FROM crops WHERE crop_code = ?", (crop_code,)).fetchone():
            crop_code = f"{crop_code}-{int(time.time()) % 100}"

        cur = conn.execute(
            """INSERT INTO crops (crop_code, farmer_id, crop_name, variety, sowing_date, harvesting_date,
               expected_rate, expected_quantity, expected_advance, price_confirmation, location_name,
               latitude, longitude, other_info, status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Open', ?)""",
            (
                crop_code,
                user["id"],
                req.crop_name.strip(),
                req.variety.strip(),
                req.sowing_date,
                req.harvesting_date,
                req.expected_rate,
                req.expected_quantity,
                req.expected_advance,
                req.price_confirmation,
                req.location_name.strip(),
                req.latitude,
                req.longitude,
                req.other_info.strip(),
                now,
            ),
        )
        conn.commit()
        crop_id = cur.lastrowid
        row = dict(
            conn.execute(
                """SELECT c.*, u.full_name AS farmer_name, u.phone AS farmer_phone,
                          u.organization_or_farm AS farm_name
                   FROM crops c JOIN users u ON c.farmer_id = u.id WHERE c.id = ?""",
                (crop_id,),
            ).fetchone()
        )
        log_transaction(
            "Crop Listing + GPS",
            "farmer",
            (time.perf_counter() - t0) * 1000,
            "Amazon RDS (MySQL)",
            f"Added {crop_code} ({req.crop_name})",
        )
        return {"crop": row}
    finally:
        conn.close()


@app.put("/api/crops/{crop_id}")
def update_crop(crop_id: int, req: CropCreateRequest, user: dict = Depends(get_current_user)):
    conn = get_connection()
    try:
        existing = conn.execute("SELECT * FROM crops WHERE id = ?", (crop_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Crop not found.")
        if existing["farmer_id"] != user["id"]:
            raise HTTPException(status_code=403, detail="You can only edit your own crops.")

        conn.execute(
            """UPDATE crops SET crop_name = ?, variety = ?, sowing_date = ?, harvesting_date = ?,
               expected_rate = ?, expected_quantity = ?, expected_advance = ?, price_confirmation = ?,
               location_name = ?, latitude = ?, longitude = ?, other_info = ?
               WHERE id = ?""",
            (
                req.crop_name.strip(),
                req.variety.strip(),
                req.sowing_date,
                req.harvesting_date,
                req.expected_rate,
                req.expected_quantity,
                req.expected_advance,
                req.price_confirmation,
                req.location_name.strip(),
                req.latitude,
                req.longitude,
                req.other_info.strip(),
                crop_id,
            ),
        )
        conn.commit()
        updated = dict(conn.execute("SELECT * FROM crops WHERE id = ?", (crop_id,)).fetchone())
        return {"crop": updated}
    finally:
        conn.close()


@app.delete("/api/crops/{crop_id}")
def delete_crop(crop_id: int, user: dict = Depends(get_current_user)):
    conn = get_connection()
    try:
        existing = conn.execute("SELECT * FROM crops WHERE id = ?", (crop_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Crop not found.")
        if existing["farmer_id"] != user["id"]:
            raise HTTPException(status_code=403, detail="You can only delete your own crops.")
        conn.execute("DELETE FROM crops WHERE id = ?", (crop_id,))
        conn.commit()
        return {"deleted": True, "crop_id": crop_id}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Bidirectional Analysis & Smart Contracts Endpoints
# ---------------------------------------------------------------------------

@app.post("/api/analyze")
def run_bidirectional_analysis(req: AnalyzeRequest):
    t0 = time.perf_counter()
    analysis = analyze_bidirectional_match(
        farmer_rate=req.farmer_rate,
        farmer_qty=req.farmer_qty,
        farmer_advance=req.farmer_advance,
        price_confirmation=req.price_confirmation,
        buyer_rate=req.buyer_rate,
        buyer_qty=req.buyer_qty,
        buyer_advance=req.buyer_advance,
        contract_model=req.contract_model,
    )
    analysis["analysis_latency_ms"] = round((time.perf_counter() - t0) * 1000, 2)
    return analysis


@app.get("/api/contracts")
def list_contracts(user: dict = Depends(get_current_user)):
    conn = get_connection()
    try:
        role_col = "ct.farmer_id" if user["role"] == "farmer" else "ct.buyer_id"
        rows = conn.execute(
            f"""
            SELECT ct.*,
                   c.crop_code, c.crop_name, c.variety, c.sowing_date, c.harvesting_date,
                   c.expected_rate, c.expected_quantity, c.expected_advance, c.price_confirmation,
                   c.location_name, c.latitude, c.longitude,
                   f.full_name AS farmer_name, f.phone AS farmer_phone, f.organization_or_farm AS farm_name,
                   b.full_name AS buyer_name, b.phone AS buyer_phone, b.organization_or_farm AS buyer_org,
                   b.location AS buyer_location
            FROM contracts ct
            JOIN crops c ON ct.crop_id = c.id
            JOIN users f ON ct.farmer_id = f.id
            JOIN users b ON ct.buyer_id = b.id
            WHERE {role_col} = ?
            ORDER BY ct.id DESC
            """,
            (user["id"],),
        ).fetchall()

        result = []
        for r in rows:
            item = dict(r)
            item["analysis"] = analyze_bidirectional_match(
                farmer_rate=item["expected_rate"],
                farmer_qty=item["expected_quantity"],
                farmer_advance=item["expected_advance"],
                price_confirmation=item["price_confirmation"],
                buyer_rate=item["offered_rate"],
                buyer_qty=item["requested_quantity"],
                buyer_advance=item["offered_advance"],
                contract_model=item["contract_model"],
            )
            result.append(item)
        return {"contracts": result}
    finally:
        conn.close()


@app.post("/api/contracts")
def create_contract_proposal(req: ContractProposalRequest, user: dict = Depends(get_current_user)):
    if user["role"] != "buyer":
        raise HTTPException(status_code=403, detail="Only buyers can initiate smart contract proposals.")
    t0 = time.perf_counter()
    conn = get_connection()
    try:
        crop = conn.execute("SELECT * FROM crops WHERE id = ?", (req.crop_id,)).fetchone()
        if not crop:
            raise HTTPException(status_code=404, detail="Crop listing not found.")

        analysis = analyze_bidirectional_match(
            farmer_rate=crop["expected_rate"],
            farmer_qty=crop["expected_quantity"],
            farmer_advance=crop["expected_advance"],
            price_confirmation=crop["price_confirmation"],
            buyer_rate=req.offered_rate,
            buyer_qty=req.requested_quantity,
            buyer_advance=req.offered_advance,
            contract_model=req.contract_model,
        )

        now = datetime.utcnow().isoformat()
        next_num = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM contracts").fetchone()[0]
        contract_code = generate_contract_code(next_num)
        total_value = round(req.offered_rate * req.requested_quantity, 2)

        payload_for_hash = {
            "contract_code": contract_code,
            "crop_code": crop["crop_code"],
            "farmer_id": crop["farmer_id"],
            "buyer_id": user["id"],
            "offered_rate": req.offered_rate,
            "requested_quantity": req.requested_quantity,
            "offered_advance": req.offered_advance,
            "contract_model": req.contract_model,
            "timestamp": now,
        }
        contract_hash = generate_contract_hash(payload_for_hash)
        s3_result = aws_service.archive_contract_to_s3(contract_code, payload_for_hash)

        cur = conn.execute(
            """INSERT INTO contracts (contract_code, crop_id, farmer_id, buyer_id, contract_model,
               offered_rate, requested_quantity, offered_advance, total_value, compatibility_score,
               buyer_notes, farmer_response_notes, status, contract_hash, s3_uri, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', 'Pending', ?, ?, ?, ?)""",
            (
                contract_code,
                crop["id"],
                crop["farmer_id"],
                user["id"],
                req.contract_model,
                req.offered_rate,
                req.requested_quantity,
                req.offered_advance,
                total_value,
                analysis["compatibility_score"],
                req.buyer_notes.strip(),
                contract_hash,
                s3_result["s3_uri"],
                now,
                now,
            ),
        )
        conn.commit()
        contract_id = cur.lastrowid
        log_transaction(
            "Smart Contract Proposal",
            "buyer",
            (time.perf_counter() - t0) * 1000,
            "Amazon RDS + S3",
            f"Created {contract_code} (Score {analysis['compatibility_score']}%)",
        )
        return {
            "contract_id": contract_id,
            "contract_code": contract_code,
            "contract_hash": contract_hash,
            "s3_archive": s3_result,
            "analysis": analysis,
        }
    finally:
        conn.close()


@app.patch("/api/contracts/{contract_id}/respond")
def respond_to_contract(contract_id: int, req: ContractResponseRequest, user: dict = Depends(get_current_user)):
    if user["role"] != "farmer":
        raise HTTPException(status_code=403, detail="Only farmers can accept or reject smart contracts.")
    t0 = time.perf_counter()
    conn = get_connection()
    try:
        ct = conn.execute("SELECT * FROM contracts WHERE id = ?", (contract_id,)).fetchone()
        if not ct:
            raise HTTPException(status_code=404, detail="Contract not found.")
        if ct["farmer_id"] != user["id"]:
            raise HTTPException(status_code=403, detail="You can only respond to contracts for your own crops.")

        now = datetime.utcnow().isoformat()
        conn.execute(
            """UPDATE contracts SET status = ?, farmer_response_notes = ?, updated_at = ? WHERE id = ?""",
            (req.decision, req.farmer_response_notes.strip(), now, contract_id),
        )
        if req.decision == "Accepted":
            conn.execute("UPDATE crops SET status = 'Contracted' WHERE id = ?", (ct["crop_id"],))

        conn.commit()

        # Re-archive updated state to S3
        s3_result = aws_service.archive_contract_to_s3(
            ct["contract_code"],
            {
                "contract_code": ct["contract_code"],
                "status": req.decision,
                "farmer_response_notes": req.farmer_response_notes.strip(),
                "updated_at": now,
                "contract_hash": ct["contract_hash"],
            },
        )
        log_transaction(
            f"Contract {req.decision}",
            "farmer",
            (time.perf_counter() - t0) * 1000,
            "Amazon RDS + S3",
            f"{ct['contract_code']} -> {req.decision}",
        )
        return {"status": req.decision, "contract_code": ct["contract_code"], "s3_archive": s3_result}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Serve Frontend Static Files
# ---------------------------------------------------------------------------

if (FRONTEND_DIR / "css").exists():
    app.mount("/css", StaticFiles(directory=str(FRONTEND_DIR / "css")), name="css")
if (FRONTEND_DIR / "js").exists():
    app.mount("/js", StaticFiles(directory=str(FRONTEND_DIR / "js")), name="js")


@app.get("/robots.txt", include_in_schema=False)
def serve_robots():
    content = (
        "User-agent: *\n"
        "Allow: /\n"
        "Sitemap: https://smart-contract-farming-aws-production.up.railway.app/sitemap.xml\n"
    )
    return Response(content=content, media_type="text/plain")


@app.get("/sitemap.xml", include_in_schema=False)
def serve_sitemap():
    content = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        "  <url>\n"
        "    <loc>https://smart-contract-farming-aws-production.up.railway.app/</loc>\n"
        "    <changefreq>weekly</changefreq>\n"
        "    <priority>1.0</priority>\n"
        "  </url>\n"
        "</urlset>\n"
    )
    return Response(content=content, media_type="application/xml")


@app.get("/")
def serve_index():
    return FileResponse(str(FRONTEND_DIR / "index.html"))
