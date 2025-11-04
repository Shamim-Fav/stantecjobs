import streamlit as st
import requests
import json
import datetime
import pandas as pd
import os
import glob
import time # To simulate scraping progress

# --- Configuration ---
BASE_URL = "https://prod-search-api.jobsyn.org/api/v1/solr/search"
API_HOST = "prod-search-api.jobsyn.org"

# NOTE: For deployment, it's best practice to use Streamlit secrets
# However, using hardcoded values for a simple demo is okay.
CORRECT_ORIGIN = "https://stantec.jobs"
CORRECT_REFERER = "https://stantec.jobs/"

HEADERS = {
    "Host": API_HOST,
    "Origin": CORRECT_ORIGIN,
    "Referer": CORRECT_REFERER,
    "x-origin": "stantec.jobs",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36",
    "Accept": "application/json",
    "Accept-Encoding": "gzip, deflate, br, zstd",
    "Accept-Language": "en-US,en;q=0.9",
    "sec-fetch-dest": "empty",
    "sec-fetch-mode": "cors",
    "sec-fetch-site": "cross-site",
}
# ---------------------

# --- Utility Functions ---

# Use a temporary directory for file operations in Streamlit
TEMP_DIR = "temp_data"
if not os.path.exists(TEMP_DIR):
    os.makedirs(TEMP_DIR)


def save_data_to_json(data, filename):
    """Saves a Python dictionary to a JSON file in the temp directory."""
    filepath = os.path.join(TEMP_DIR, filename)
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)
    return filepath


def scrape_stantec_data(page_number, status_placeholder):
    """Sends a GET request and saves the response."""
    params = {"page": page_number, "num_items": 50}
    
    status_placeholder.info(f"Scraping Page {page_number}...")
    
    try:
        response = requests.get(BASE_URL, headers=HEADERS, params=params, timeout=20)
        response.raise_for_status() 

        data = response.json()
        
        timestamp = datetime.datetime.now().strftime("%Y%m%d")
        filename = f"stantec_jobs_page_{page_number}_{timestamp}.json"
        save_data_to_json(data, filename)
        
        status_placeholder.success(f"Page {page_number} successful!")
        return data
        
    except requests.exceptions.RequestException as e:
        status_placeholder.error(f"❌ Error scraping Page {page_number}: {e}")
        return None


def combine_json_to_csv(file_pattern, output_csv_filename, status_placeholder):
    """Finds all JSON files, extracts job records, and saves to CSV."""
    
    status_placeholder.info("Starting CSV combination...")
    
    # Adjust pattern to look inside the TEMP_DIR
    search_pattern = os.path.join(TEMP_DIR, file_pattern)
    all_files = glob.glob(search_pattern)

    if not all_files:
        status_placeholder.warning("No JSON files found for combination.")
        return None

    all_jobs_data = []

    for filename in all_files:
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
                # Robustly check most likely keys
                job_records = []
                if 'docs' in data:
                    job_records = data['docs']
                elif 'jobs' in data:
                    job_records = data['jobs']
                elif 'response' in data and 'docs' in data['response']:
                    job_records = data['response']['docs']
                elif 'data' in data and isinstance(data['data'], list):
                    job_records = data['data']
                
                if job_records:
                    all_jobs_data.extend(job_records)

        except Exception as e:
            st.error(f"Error parsing {os.path.basename(filename)}: {e}")

    if all_jobs_data:
        df = pd.DataFrame(all_jobs_data)
        
        # Save the final CSV to the main working directory for easy download
        df.to_csv(output_csv_filename, index=False, encoding='utf-8')
        status_placeholder.success(f"✅ Combined **{len(all_jobs_data)}** records into **{output_csv_filename}**.")
        return df
    else:
        status_placeholder.error("⚠️ No job records were successfully extracted.")
        return None

# --- Streamlit App ---

st.set_page_config(
    page_title="Stantec Job Scraper", 
    layout="wide", 
    page_icon="👷"
)

st.title("👷 Stantec Job Board Scraper")
st.markdown("Use this tool to scrape recent job listings from the Stantec careers portal and download a combined CSV file.")

# Input for number of pages
pages_to_scrape = st.number_input(
    "Number of Pages to Scrape (50 Jobs per Page):", 
    min_value=1, 
    max_value=10, 
    value=2, 
    step=1
)

# Execution Button
if st.button("🚀 Start Scraping and Combine Data", type="primary"):
    
    # 1. Initialize placeholders and progress bar
    progress_bar = st.progress(0, text="Starting...")
    status_placeholder = st.empty()
    
    # Clear previous files (optional, but good for clean runs)
    for f in glob.glob(os.path.join(TEMP_DIR, "stantec_jobs_page_*.json")):
        os.remove(f)

    # 2. Scraping Phase
    all_scraped_data = {}
    for page in range(1, pages_to_scrape + 1):
        scraped_data = scrape_stantec_data(page, status_placeholder)
        
        if scraped_data:
            all_scraped_data[f"page_{page}"] = scraped_data
        
        # Update progress bar
        progress = page / pages_to_scrape
        progress_bar.progress(int(progress * 90), text=f"Scraping {page}/{pages_to_scrape} pages...")
        time.sleep(0.1) # UI update delay

    progress_bar.progress(90, text="Scraping complete. Combining data...")
    
    # 3. Combination Phase
    CSV_FILENAME = "stantec_jobs_combined.csv"
    
    # The file pattern needs to match how files were saved in the temp directory
    df_combined = combine_json_to_csv("stantec_jobs_page_*.json", CSV_FILENAME, status_placeholder)

    progress_bar.progress(100, text="Process Complete!")

    # 4. Download Link
    if df_combined is not None and not df_combined.empty:
        csv_data = df_combined.to_csv(index=False).encode('utf-8')
        st.download_button(
            label="⬇️ Download Combined CSV",
            data=csv_data,
            file_name=CSV_FILENAME,
            mime="text/csv",
            key='download-csv'
        )
        st.subheader("Data Preview:")
        st.dataframe(df_combined.head(10))
    else:
        st.error("Could not generate a combined CSV file.")
        
    status_placeholder.empty() # Clear final status

st.markdown("---")
st.info("The temporary JSON files are stored locally and are cleaned up on subsequent runs.")