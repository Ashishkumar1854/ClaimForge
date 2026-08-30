from app.services.claim_intelligence import extract_claim_intelligence

def extract_claims(text: str) -> list:
    if not text or not text.strip():
        return []

    try:
        claims = extract_claim_intelligence(text)
        print(f"CLAIMS PARSED: {len(claims)}")
        return claims
    except Exception as e:
        print(f"Error extracting claims: {e}")
        raise
