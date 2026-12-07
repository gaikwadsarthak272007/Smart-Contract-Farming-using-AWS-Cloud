"""
Bidirectional Analysis & Smart Contract Matching Engine.
Implements the core algorithm from 'Smart Contract Farming using AWS Cloud':
- Evaluates Farmer Requirements (expected rate, quantity, advance, price confirmation)
  against Buyer Requirements (offered rate, requested quantity, advance, contract type).
- Computes Bidirectional Compatibility Score (0-100), Price Risk Mitigation Index,
  Estimated Farmer Profit/Loss Margin, and generates deterministic SHA-256 Smart Contract Hash.
"""

import hashlib
import json
from datetime import datetime


CONTRACT_MODELS = {
    "fixed_price": {
        "label": "Fixed-Price Guarantee",
        "risk_reduction_bonus": 15,
        "description": "Guarantees pre-agreed price per quintal at harvest, eliminating market price volatility."
    },
    "production_management": {
        "label": "Production Management + Price Guarantee",
        "risk_reduction_bonus": 20,
        "description": "Includes fixed price guarantee plus 3-5 agronomist extension visits during cultivation."
    },
    "input_supply": {
        "label": "Input Supply + Extension + Price Guarantee",
        "risk_reduction_bonus": 22,
        "description": "Provides certified seeds/fertilizer advance deducted at harvest, plus training & fixed price."
    }
}


def analyze_bidirectional_match(
    farmer_rate: float,
    farmer_qty: float,
    farmer_advance: float,
    price_confirmation: str,
    buyer_rate: float,
    buyer_qty: float,
    buyer_advance: float,
    contract_model: str = "fixed_price",
    estimated_cultivation_cost_per_qtl: float = None
) -> dict:
    """Perform bidirectional requirement analysis between Farmer and Buyer."""
    if estimated_cultivation_cost_per_qtl is None:
        # Realistic baseline cultivation cost ~62% of expected rate for profit/loss modeling
        estimated_cultivation_cost_per_qtl = round(farmer_rate * 0.62, 2)

    # 1. Price Alignment Score (45% weight)
    if farmer_rate <= 0:
        price_ratio = 1.0
    else:
        price_ratio = buyer_rate / farmer_rate

    if price_ratio >= 1.0:
        price_score = 100.0
    elif price_confirmation == "Negotiable" and price_ratio >= 0.85:
        price_score = 70.0 + ((price_ratio - 0.85) / 0.15) * 30.0
    elif price_ratio >= 0.80:
        price_score = max(30.0, (price_ratio / 1.0) * 85.0)
    else:
        price_score = max(10.0, price_ratio * 60.0)

    # 2. Quantity Alignment Score (30% weight)
    if farmer_qty <= 0:
        qty_score = 100.0
    else:
        qty_ratio = min(buyer_qty, farmer_qty) / farmer_qty
        qty_score = 40.0 + (qty_ratio * 60.0)
        if buyer_qty > farmer_qty:
            qty_score = max(55.0, 100.0 - ((buyer_qty - farmer_qty) / farmer_qty) * 35.0)

    # 3. Advance / Working Capital Alignment Score (25% weight)
    if farmer_advance <= 0:
        adv_score = 100.0
    else:
        adv_ratio = min(buyer_advance / farmer_advance, 1.25)
        adv_score = min(100.0, 35.0 + adv_ratio * 65.0)

    raw_score = (0.45 * price_score) + (0.30 * qty_score) + (0.25 * adv_score)

    # Bonus for fixed-price risk elimination
    model_info = CONTRACT_MODELS.get(contract_model, CONTRACT_MODELS["fixed_price"])
    if price_confirmation == "Fixed" and price_ratio < 0.98:
        raw_score -= 8.0

    compatibility_score = round(min(99.5, max(12.0, raw_score)), 1)

    # Financial & Profit/Loss Analysis
    effective_qty = min(buyer_qty, farmer_qty) if farmer_qty > 0 else buyer_qty
    total_contract_value = round(buyer_rate * buyer_qty, 2)
    cultivation_cost_total = round(estimated_cultivation_cost_per_qtl * buyer_qty, 2)
    net_farmer_profit = round(total_contract_value - cultivation_cost_total, 2)
    profit_margin_pct = round(
        (net_farmer_profit / total_contract_value) * 100, 1
    ) if total_contract_value > 0 else 0.0

    rate_delta = round(buyer_rate - farmer_rate, 2)
    rate_delta_pct = round((rate_delta / farmer_rate) * 100, 1) if farmer_rate > 0 else 0.0

    if compatibility_score >= 82:
        verdict = "Strong Bidirectional Match"
        recommendation = "Recommended for immediate smart contract execution."
    elif compatibility_score >= 62:
        verdict = "Moderate Match (Negotiable)"
        recommendation = "Terms are close; minor rate or advance adjustment advised."
    else:
        verdict = "Low Alignment"
        recommendation = "Significant gap between farmer expectation and buyer offer."

    return {
        "compatibility_score": compatibility_score,
        "verdict": verdict,
        "recommendation": recommendation,
        "contract_model_label": model_info["label"],
        "contract_model_description": model_info["description"],
        "price_score": round(price_score, 1),
        "quantity_score": round(qty_score, 1),
        "advance_score": round(adv_score, 1),
        "total_contract_value": total_contract_value,
        "advance_amount": round(buyer_advance, 2),
        "balance_on_delivery": round(max(0.0, total_contract_value - buyer_advance), 2),
        "estimated_cultivation_cost": cultivation_cost_total,
        "estimated_farmer_profit": net_farmer_profit,
        "profit_margin_pct": profit_margin_pct,
        "rate_delta": rate_delta,
        "rate_delta_pct": rate_delta_pct,
        "effective_quantity_qtl": effective_qty,
    }


def generate_contract_hash(contract_payload: dict) -> str:
    """Generate a deterministic SHA-256 hash representing the immutable smart contract."""
    canonical = json.dumps(contract_payload, sort_keys=True, default=str)
    return "0x" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def generate_contract_code(contract_id: int) -> str:
    year = datetime.utcnow().year
    return f"SCF-{year}-{contract_id:04d}"
