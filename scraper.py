import asyncio
import json
import random
import sys
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

# Force Windows terminals to decode UTF-8 Korean text properly without crashing
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')

BASE_URL = "https://www.oliveyoung.co.kr/store/goods/getGoodsDetail.do?goodsNo="

async def deep_scrape_product(page, product_id):
    # 1. INITIALIZE DATA DICTIONARY WITH INGREDIENT FIELD
    product_data = {
        "product_id": product_id,
        "name": "Unknown",
        "brand": "Unknown",
        "description": "",
        "raw_ingredients": "Unknown/Not Listed",  # <-- Added here
        "reviews": [],
        "qa_disclaimers": []
    }
    
    target_url = f"{BASE_URL}{product_id}"
    try:
        # Navigate with a realistic DOM load expectation
        response = await page.goto(target_url, wait_until="domcontentloaded", timeout=60000)
        await asyncio.sleep(random.uniform(2.0, 3.5)) 
        
        # --- DYNAMIC VERIFICATION & VISUAL DEBUGGER ---
        try:
            # Look for purchase buttons or any title/brand partial matches
            await page.wait_for_selector("button:has-text('바로구매'), button:has-text('장바구니'), [class*='name' i], [class*='brand' i]", timeout=10000)
        except Exception:
            # Save screenshot only if the core container truly vanishes
            screenshot_path = f"debug_block_{product_id}.png"
            await page.screenshot(path=screenshot_path)
            print(f"[Diagnostic] Saved screenshot '{screenshot_path}' to your project folder.")

            is_broken = await page.evaluate(
                "() => !!document.getElementById('__next_error__') || document.body.innerText.includes('Application error')"
            )
            
            if is_broken:
                print(f"    [-->] Skipped: Product ID {product_id} is unavailable (Next.js Application Error).")
                return {
                    "product_id": product_id,
                    "brand": "Discontinued/Unavailable",
                    "name": "Discontinued/Unavailable",
                    "status": "Error Page"
                }

            print(f"[!] Warning: Layout didn't render for ID {product_id}.")
            input("[ACTION REQUIRED] Check the browser window/screenshot, clear any blocks, then press ENTER here...")
            
            try:
                await page.wait_for_selector("button:has-text('바로구매'), [class*='name' i]", timeout=10000)
            except Exception:
                print(f"[!] Main metadata container elements completely failed to load for ID {product_id}")
        # ----------------------------------------------

        # 2. Parse Core HTML Metadata with case-insensitive partial fallbacks
        soup = BeautifulSoup(await page.content(), 'html.parser')
        
        brand_elem = soup.select_one(".search_prd_brand, .prd_brand, #moveBrandShop, [class*='brand' i], [id*='brand' i]")
        if brand_elem: 
            raw_brand = brand_elem.get_text(strip=True)
            product_data["brand"] = raw_brand.replace(">", "").strip()
        
        name_elem = soup.select_one("p.prd_name, .prd_name, .prd_info_area .name, [class*='name' i], h2, h3")
        if name_elem: 
            product_data["name"] = name_elem.get_text(strip=True)
        
        desc_elem = soup.select_one(".prd_detail_info, #artcGoodsDtlInfo, .goods_tab_comment, [class*='detail' i]")
        if desc_elem: 
            product_data["description"] = desc_elem.get_text(strip=True)

        # --- NEW ROAD: EXTRACT RAW INGREDIENTS TEXT ---
        # Strategy A: Try known explicit structural container tags
        ing_elem = soup.select_one("#artcIngredients, .content_ingredients, [id*='Ingredient' i], [class*='ingredient' i]")
        if ing_elem:
            product_data["raw_ingredients"] = ing_elem.get_text(strip=True)
        else:
            # Strategy B Fallback: Scan technical specs tables for the cell labeled "전성분"
            for th in soup.find_all(["th", "td", "dt"]):
                label_text = th.get_text(strip=True)
                if "전성분" in label_text:
                    # Find its immediate next sibling value column
                    next_node = th.find_next_sibling(["td", "dd", "div"])
                    if next_node:
                        product_data["raw_ingredients"] = next_node.get_text(strip=True)
                        break
        # ----------------------------------------------
        
        # 3. Extract Reviews Tab Dynamic Content
        review_tab = page.locator("#reviewInfo")
        if await review_tab.count() > 0:
            await review_tab.click()
            await asyncio.sleep(random.uniform(2.0, 3.0))
            try:
                await page.wait_for_selector(".gdas_list_wrap", timeout=5000)
            except Exception:
                pass
            
            r_soup = BeautifulSoup(await page.content(), 'html.parser')
            for item in r_soup.select(".gdas_list_wrap > li")[:15]:
                score_elem = item.select_one(".score > .point")
                skin_tag_elem = item.select_one(".user_info > .skin_type")
                text_elem = item.select_one(".txt_gdas")
                
                if text_elem:
                    product_data["reviews"].append({
                        "score": score_elem.get_text(strip=True) if score_elem else "0",
                        "user_skin_type": skin_tag_elem.get_text(strip=True) if skin_tag_elem else "Not Specified",
                        "text": text_elem.get_text(strip=True)
                    })
                    
        # 4. Extract Q&A Tab Dynamic Content
        qa_tab = page.locator("#qnaInfo")
        if await qa_tab.count() > 0:
            await qa_tab.click()
            await asyncio.sleep(random.uniform(2.0, 3.0))
            
            q_soup = BeautifulSoup(await page.content(), 'html.parser')
            for item in q_soup.select(".qna_list_wrap > li"):
                q_elem = item.select_one(".qna_question")
                a_elem = item.select_one(".qna_answer")
                if q_elem and a_elem:
                    product_data["qa_disclaimers"].append({
                        "question": q_elem.get_text(strip=True),
                        "answer": a_elem.get_text(strip=True)
                    })
                    
    except Exception as e:
        print(f"[!] Error processing product execution loop {product_id}: {str(e)}")
        
    return product_data

async def main():
    try:
        with open("target_product_ids.json", "r", encoding="utf-8") as f:
            catalog = json.load(f)
    except FileNotFoundError:
        print("[!] Target file 'target_product_ids.json' not found. Run your id generator first.")
        return

    unique_ids = set()
    for cat_ids in catalog.values():
        unique_ids.update(cat_ids)
        
    target_list = list(unique_ids)
    print(f"[+] Total unique beauty products ready for extraction: {len(target_list)}")
    
    scraped_database = []
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False, args=["--disable-blink-features=AutomationControlled"])
        
        context = await browser.new_context(
            viewport={"width": 1440, "height": 900},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            extra_http_headers={
                "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
            }
        )
        page = await context.new_page()
        
        # HOMEPAGE WARMUP ROUTINE
        print("[*] Warming up browser session on Olive Young homepage...")
        await page.goto("https://www.oliveyoung.co.kr/", wait_until="domcontentloaded", timeout=60000)
        await asyncio.sleep(random.uniform(3.0, 5.0)) 
        
        for idx, pid in enumerate(target_list):
            print(f"[{idx + 1}/{len(target_list)}] Deep scraping product data for ID: {pid}")
            data = await deep_scrape_product(page, pid)
            
            print(f"    -> Parsed Brand: '{data['brand']}' | Name: '{data['name'][:20]}...'")
            scraped_database.append(data)
            
            if (idx + 1) % 5 == 0 or (idx + 1) == len(target_list):
                with open("oliveyoung_beauty_database.json", "w", encoding="utf-8") as f:
                    json.dump(scraped_database, f, indent=2, ensure_ascii=False)
                print(f"[Progress Saved] Database written with {len(scraped_database)} entries.")
                
            await asyncio.sleep(random.uniform(5.0, 8.0))
            
        await browser.close()
    print("[SUCCESS] Entire pipeline finished successfully!")

if __name__ == "__main__":
    asyncio.run(main())