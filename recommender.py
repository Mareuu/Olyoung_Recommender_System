import json

class KBeautyRecommender:
    def __init__(self, database_path):
        with open(database_path, "r", encoding="utf-8") as f:
            self.product = json.load(f) # Loading the scraped JSON
            
    def parse_warnings_and_suitability(self):
        """
        Parses raw text in description, reviews, and Q&As for logical rules.
        """
        raw_text = (
            self.product["description"] + " " + 
            " ".join([q["answer"] for q in self.product["qa_disclaimers"]]) + " " +
            " ".join([r["text"] for r in self.product["reviews"]])
        ).lower()
        
        # Rule 1: Check if pregnant-safe (임산부)
        is_pregnancy_safe = True
        if "임산부 피하" in raw_text or "임산부 권장하지" in raw_text or "avoid during pregnancy" in raw_text:
            is_pregnancy_safe = False
            
        # Rule 2: Check for sensitivity/irritation triggers
        low_irritation = True
        if "따갑" in raw_text or "자극이 있" in raw_text or "stings" in raw_text:
            low_irritation = False
            
        # Rule 3: Target active ingredients identified
        actives = []
        if any(kw in raw_text for kw in ["레티놀", "retinol"]): actives.append("retinol")
        if any(kw in raw_text for kw in ["시카", "병풀", "centella", "cica"]): actives.append("cica")
        if any(kw in raw_text for kw in ["살리실산", "bha", "salicylic"]): actives.append("bha")
        if any(kw in raw_text for kw in ["어성초", "heartleaf"]): actives.append("heartleaf")

        return {
            "is_pregnancy_safe": is_pregnancy_safe,
            "low_irritation": low_irritation,
            "actives": actives
        }

    def evaluate_suitability(self, scan_results):
        """
        Matches a computer vision scan's profile against the parsed product attributes.
        scan_results shape: { "oily": bool, "redness": bool, "sensitive": bool, "pregnant": bool }
        """
        rules = self.parse_warnings_and_suitability()
        suitability_score = 100
        rejection_reasons = []

        # 1. Absolute Blockers (Safety first)
        if scan_results.get("pregnant") and not rules["is_pregnancy_safe"]:
            return {"suitable": False, "score": 0, "reason": "Not safe for use during pregnancy."}
        
        if scan_results.get("sensitive") and not rules["low_irritation"]:
            suitability_score -= 40
            rejection_reasons.append("Reviewers with sensitive skin reported stinging/irritation.")

        # 2. Synergistic Recommendations
        # If user has skin redness, prioritize products with soothing botanical actives
        if scan_results.get("redness"):
            if "cica" in rules["actives"] or "heartleaf" in rules["actives"]:
                suitability_score += 20 # Bonus points
            else:
                suitability_score -= 10
                
        # If user has high oil/acne, check for BHA
        if scan_results.get("oily") and "bha" not in rules["actives"]:
            suitability_score -= 15
            
        # Clamp score between 0 and 100
        suitability_score = max(0, min(suitability_score, 100))
        suitable = suitability_score >= 70

        return {
            "product_name": self.product["name"],
            "brand": self.product["brand"],
            "suitable": suitable,
            "match_score": suitability_score,
            "concerns_raised": rejection_reasons,
            "detected_actives": rules["actives"]
        }

# Execution Simulation
if __name__ == "__main__":
    # Mocking a skin scan API output
    mock_scan_profile = {
        "oily": False,
        "redness": True,      # User's skin is flushed/inflamed
        "sensitive": True,    # User has sensitive skin barrier
        "pregnant": False
    }
    
    recommender = KBeautyRecommender("oliveyoung_product_data.json")
    recommendation = recommender.evaluate_suitability(mock_scan_profile)
    
    print("\n--- Recommendation Engine Output ---")
    print(json.dumps(recommendation, indent=2, ensure_ascii=False))