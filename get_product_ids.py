import asyncio
import json
import random
import re
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright
from playwright_stealth import stealth_async

TARGET_CATEGORIES = {
    "skincare": "10000010001",
    "dermo_cosmetics": "10000010008",
    "makeup_nails": "10000010002",
    "body_care": "10000010004",
    "hair_care": "10000010005"
}

CATEGORY_BASE_URL = "https://www.oliveyoung.co.kr/store/display/getMCategoryList.do?dispCatNo="
MAX_PAGES_PER_CATEGORY = 2  

async def extract_ids_from_category(page, category_name, cat_no):
    all_extracted_ids = set()
    
    for page_idx in range(1, MAX_PAGES_PER_CATEGORY + 1):
        target_url = f"{CATEGORY_BASE_URL}{cat_no}&pageIdx={page_idx}"
        print(f"[*] Crawling category [{category_name}] - Page {page_idx}...")
        
        try:
            await page.goto(target_url, wait_until="load", timeout=60000)
            # Give a brief moment for any verification overlays to manifest
            await asyncio.sleep(4) 
            
            # Verify if structural grid elements exist
            try:
                await page.wait_for_selector(".cate_prd_list, .prd_info, .goods_unit", timeout=8000)
            except Exception:
                print(f"[!] Warning: Layout didn't render. You might be staring at a verification wall.")
                # SAFEGUARD: Pause and let the user clear the block manually in the terminal
                input("[ACTION REQUIRED] Clean the verification box in the browser window, then press ENTER here to resume...")                # Re-verify after manual intervention
                await page.wait_for_selector(".cate_prd_list, .prd_info, .goods_unit", timeout=10000)
            
            await asyncio.sleep(random.uniform(1.5, 3.0)) 
            
            html = await page.content()
            soup = BeautifulSoup(html, 'html.parser')
            page_ids_found = 0
            
            # Approach A: Target standard custom tracking attributes
            data_elements = soup.find_all(lambda tag: tag.has_attr('data-ref-goodsno'))
            for elem in data_elements:
                goods_no = elem.get('data-ref-goodsno')
                if goods_no and goods_no not in all_extracted_ids:
                    all_extracted_ids.add(goods_no)
                    page_ids_found += 1
                    
            # Approach B: Fallback regex link matching
            product_links = soup.find_all('a', href=re.compile(r"goGoodsDetail"))
            for link in product_links:
                href = link.get('href', '')
                match = re.search(r"goGoodsDetail\('([^']+)'\)", href)
                if match:
                    goods_no = match.group(1)
                    if goods_no not in all_extracted_ids:
                        all_extracted_ids.add(goods_no)
                        page_ids_found += 1
                    
            print(f"[+] Found {page_ids_found} new unique IDs on page {page_idx}.")
            if page_ids_found == 0:
                print(f"[*] No more products found on page {page_idx}. Moving onward.")
                break 
                
        except Exception as e:
            print(f"[!] Error reading page {page_idx} for {category_name}: {str(e)}")
            break
            
    return list(all_extracted_ids)

async def main():
    combined_catalog = {}
    
    # Open the browser session ONCE here
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False, args=["--disable-blink-features=AutomationControlled"])
        context = await browser.new_context(
            viewport={"width": 1440, "height": 900},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            extra_http_headers={
                "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
                "Referer": "https://www.oliveyoung.co.kr/"
            }
        )
        page = await context.new_page()
        await stealth_async(page)
        
        # Loop over the categories utilizing the SAME browser page session
        for cat_name, cat_no in TARGET_CATEGORIES.items():
            ids = await extract_ids_from_category(page, cat_name, cat_no)
            combined_catalog[cat_name] = ids
            print(f"[SUCCESS] Total collected for {cat_name}: {len(ids)} products.")
            await asyncio.sleep(random.uniform(3.0, 5.0)) 
            
        await browser.close()
        
    with open("target_product_ids.json", "w", encoding="utf-8") as f:
        json.dump(combined_catalog, f, indent=2, ensure_ascii=False)
    print("\n[+] Target Catalog File Saved successfully as 'target_product_ids.json'")

if __name__ == "__main__":
    asyncio.run(main())