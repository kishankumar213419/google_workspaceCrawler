# Google Workspace Marketplace Crawler

A Python application to crawl Google Workspace Marketplace apps and save data to Google Sheets.

## Setup

### 1. Virtual Environment

The virtual environment is already created. To activate it:

```powershell
.\venv\Scripts\Activate.ps1
```

### 2. Google Sheets Credentials

To enable Google Sheets integration:

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select an existing one
3. Enable the Google Sheets API and Google Drive API
4. Create a Service Account and download the JSON key
5. Rename the downloaded file to `credentials.json` and place it in this directory
6. Share your Google Sheet with the service account email (found in the JSON file)

### 3. Configuration

Edit `google_workspaceCrawler.py` to customize:

- `TARGET_DISCOVERY_COUNT` - Number of apps to discover before crawling (default: 50)
- `BATCH_SIZE` - Number of apps to crawl per batch (default: 10)
- `MIN_DELAY` / `MAX_DELAY` - Delay range between requests (default: 2-5 seconds)

## Usage

```powershell
# Activate venv
.\venv\Scripts\Activate.ps1

# Run the crawler
python google_workspaceCrawler.py
```

## How It Works

### Discovery Phase
1. Clears `discoverdApp.json` for fresh discovery
2. Visits Google Workspace Marketplace homepage
3. Discovers apps by scrolling and extracting links
4. Skips links already in `crawledLink.txt`
5. Saves discovered apps to `discoverdApp.json`
6. Automatically starts crawling phase when target count is reached

### Crawling Phase
1. Checks for uncrawled apps in `discoverdApp.json`
2. Crawls apps in batches of 10
3. Extracts app details (name, developer, rating, description, etc.)
4. Saves each batch to:
   - `output/` folder (JSON files)
   - Google Sheets (if credentials configured)
   - Updates `crawledLink.txt`
   - Updates `discoverdApp.json` with `crawled: true`
5. Automatically starts new discovery when all apps are crawled

## Files

- `google_workspaceCrawler.py` - Main crawler script
- `crawledLink.txt` - List of already crawled URLs
- `discoverdApp.json` - Currently discovered apps with crawl status
- `output/` - Folder containing batch output files
- `credentials.json` - Google Sheets API credentials (you need to add this)

## Destination

- **Google Sheet ID**: `11dJOuTBNW3LhhqjDvV_YLu8a-dp9UL0qBhXZwTrfmBw`
- **Sheet Name**: `google_workspace`
