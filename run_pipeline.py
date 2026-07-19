import asyncio
import subprocess
import os
import sys
from cleaner import DataCleaner

async def execute_sub_pipeline(script_name):
    """Executes a python sub-script inside the same environment shell."""
    print(f"\n==================================================")
    print(f"Executing: {script_name}")
    print(f"==================================================")
    
    # Run script using python interpreter from the current VS Code environment
    process = await asyncio.create_subprocess_exec(
        sys.executable, script_name,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )

    # Stream logs to terminal in real-time
    while True:
        line = await process.stdout.readline()
        if not line:
            break
        print(line.decode('utf-8', errors='ignore').strip())

    # Wait for completion
    stderr_data = await process.stderr.read()
    status = await process.wait()

    if status != 0:
        print(f"[!] Pipeline Error in {script_name}: {stderr_data.decode('utf-8')}")
        return False
    return True

async def run_entire_pipeline():
    print("[*] Starting Olive Young Data Pipeline...")

    # Step 1: Collect targeted product ID list
    if not await execute_sub_pipeline("get_product_ids.py"):
        print("[!] Stopping pipeline. Product ID collection failed.")
        return

    # Check that ID file was generated
    if not os.path.exists("target_product_ids.json"):
        print("[!] Stopping pipeline. Missing target ID catalog file.")
        return

    # Step 2: Execute deep scraper
    if not await execute_sub_pipeline("scraper.py"):
        print("[!] Stopping pipeline. Deep scraping failed.")
        return

    # Check that raw DB file was generated
    raw_db_path = "oliveyoung_beauty_database.json"
    if not os.path.exists(raw_db_path):
        print("[!] Stopping pipeline. Raw crawled database file not found.")
        return

    # Step 3: Run textual clean/extract processes
    print("\n==================================================")
    print("Executing Cleaning & Normalization Layer")
    print("==================================================")
    cleaner = DataCleaner(raw_db_path, "cleaned_oliveyoung_database.json")
    success = cleaner.clean_database()

    if success:
        print("\n[✓✓✓] ENTIRE PIPELINE COMPLETED SUCCESSFULLY!")
        print("[*] Final clean output file: 'cleaned_oliveyoung_database.json'")
    else:
        print("[!] Pipeline completed but clean execution failed.")

if __name__ == "__main__":
    asyncio.run(run_entire_pipeline())