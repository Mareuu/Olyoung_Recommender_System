import json
import re

class DataCleaner:
    def __init__(self, raw_filepath, clean_filepath):
        self.raw_filepath = raw_filepath
        self.clean_filepath = clean_filepath

    def clean_korean_text(self, text):
        """Standardizes spacing, strips raw HTML, system templates, and emojis."""
        if not text:
            return ""
        # 1. Strip HTML tags
        text = re.sub(r'<[^>]*>', ' ', text)
        # 2. Remove typical customer service templates (e.g., 안녕하세요 고객님...)
        text = re.sub(r'(안녕하세요\s+)?고객님.*?(감사합니다|바랍니다)[.]?', '', text, flags=re.DOTALL)
        # 3. Retain only Korean characters, English, numbers, and basic punctuation
        text = re.sub(r'[^가-힣ㄱ-ㅎㅏ-ㅣa-zA-Z0-9\s.,!?~]', '', text)
        # 4. Collapse multiple spaces into one
        text = re.sub(r'\s+', ' ', text).strip()
        return text

    def extract_skin_tags(self, combined_text):
        """Performs simple heuristic NLP tags based on cleaned text indicators."""
        text_lower = combined_text.lower()
        return {
            "has_cica": any(kw in text_lower for kw in ["시카", "병풀", "cica", "centella"]),
            "has_retinol": any(kw in text_lower for kw in ["레티놀", "retinol"]),
            "has_bha_salicylic": any(kw in text_lower for kw in ["바하", "bha", "살리실산", "salicylic"]),
            "sensitive_safe": any(kw in text_lower for kw in ["민감성", "순한", "자극 없는", "sensitive", "low irritation"]) and not any(kw in text_lower for kw in ["따갑", "자극이 있", "붉어짐"]),
            "pregnancy_safe": not any(kw in text_lower for kw in ["임산부 피하", "임산부 권장하지", "avoid during pregnancy"])
        }

    def clean_database(self):
        print(f"[*] Starting raw database cleaning on: {self.raw_filepath}")
        try:
            with open(self.raw_filepath, "r", encoding="utf-8") as f:
                raw_data = json.load(f)
        except Exception as e:
            print(f"[!] Clean Fail: Could not open source database. {str(e)}")
            return False

        cleaned_data = []
        for item in raw_data:
            # Skip corrupted/empty crawl items
            if not item or item.get("name") == "Unknown":
                continue

            # Clean product basic attributes
            cleaned_desc = self.clean_korean_text(item.get("description", ""))
            
            # Clean Reviews
            cleaned_reviews = []
            for r in item.get("reviews", []):
                cleaned_text = self.clean_korean_text(r.get("text", ""))
                if cleaned_text:
                    cleaned_reviews.append({
                        "score": r.get("score", "0"),
                        "user_skin_type": r.get("user_skin_type", "Not Specified").strip(),
                        "text": cleaned_text
                    })
            
            # Clean Q&As
            cleaned_qas = []
            for qa in item.get("qa_disclaimers", []):
                q_clean = self.clean_korean_text(qa.get("question", ""))
                a_clean = self.clean_korean_text(qa.get("answer", ""))
                if q_clean or a_clean:
                    cleaned_qas.append({
                        "question": q_clean,
                        "answer": a_clean
                    })

            # Generate dynamic categorical tags for the recommender matching query
            aggregate_text = cleaned_desc + " " + " ".join([r["text"] for r in cleaned_reviews]) + " " + " ".join([qa["answer"] for qa in cleaned_qas])
            extracted_features = self.extract_skin_tags(aggregate_text)

            cleaned_data.append({
                "product_id": item.get("product_id"),
                "name": item.get("name"),
                "brand": item.get("brand"),
                "description": cleaned_desc,
                "reviews": cleaned_reviews,
                "qa_disclaimers": cleaned_qas,
                "extracted_features": extracted_features
            })

        # Save Cleaned Output
        with open(self.clean_filepath, "w", encoding="utf-8") as f:
            json.dump(cleaned_data, f, indent=2, ensure_ascii=False)
            
        print(f"[✓] Data cleaning complete. Structured output saved to: {self.clean_filepath}")
        return True

if __name__ == "__main__":
    # Test individual file cleaner execution
    cleaner = DataCleaner("oliveyoung_beauty_database.json", "cleaned_oliveyoung_database.json")
    cleaner.clean_database()