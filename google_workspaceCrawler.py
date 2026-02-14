"""
Google Workspace Marketplace Crawler
Crawls apps from Google Workspace Marketplace and saves to Google Sheets
"""

import os
import json
import time
import random
import asyncio
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional

import gspread
from google.oauth2.service_account import Credentials
from playwright.async_api import async_playwright, Browser, Page

# Configuration
BASE_DIR = Path(__file__).parent
OUTPUT_DIR = BASE_DIR / "output"
CRAWLED_LINKS_FILE = BASE_DIR / "crawledLink.txt"
DISCOVERED_APPS_FILE = BASE_DIR / "discoverdApp.json"
CREDENTIALS_FILE = BASE_DIR / "credentials.json"

# Google Sheet Configuration
GOOGLE_SHEET_ID = "11dJOuTBNW3LhhqjDvV_YLu8a-dp9UL0qBhXZwTrfmBw"
SHEET_NAME = "google_workspace"

# Crawler Configuration
BASE_URL = "https://workspace.google.com/marketplace"
BATCH_SIZE = 10
TARGET_DISCOVERY_COUNT = 100  # Number of apps to discover before crawling
MIN_DELAY = 10  # Minimum delay between requests (seconds)
MAX_DELAY = 10  # Maximum delay between requests (seconds)
APP_CRAWL_COOLDOWN = 8  # Base cooldown between each app crawl (seconds)
APP_COOLDOWN_VARIANCE = 5  # Random variance added to cooldown (0 to this value)

# Google Workspace Marketplace Categories
MARKETPLACE_CATEGORIES = [
    'business-tools',
    'communication',
    'creativity',
    'education',
    'productivity',
    'project-management',
    'security-it',
    'social-entertainment',
    'utilities'
]


class GoogleWorkspaceCrawler:
    def __init__(self):
        self.browser: Optional[Browser] = None
        self.page: Optional[Page] = None
        self.crawled_links: set = set()
        self.discovered_apps: List[Dict] = []
        self.google_sheet = None
        
        # Ensure directories exist
        OUTPUT_DIR.mkdir(exist_ok=True)
        
        # Load crawled links
        self._load_crawled_links()
        
        # Load discovered apps
        self._load_discovered_apps()
    
    def _load_crawled_links(self):
        """Load previously crawled links from file"""
        if CRAWLED_LINKS_FILE.exists():
            with open(CRAWLED_LINKS_FILE, 'r', encoding='utf-8') as f:
                self.crawled_links = set(line.strip() for line in f if line.strip())
        print(f"Loaded {len(self.crawled_links)} previously crawled links")
    
    def _save_crawled_link(self, link: str):
        """Append a crawled link to file"""
        with open(CRAWLED_LINKS_FILE, 'a', encoding='utf-8') as f:
            f.write(f"{link}\n")
            f.flush()  # Ensure data is written immediately
        self.crawled_links.add(link)
        print(f"    Saved link to crawledLink.txt")
    
    def _load_discovered_apps(self):
        """Load discovered apps from JSON file"""
        if DISCOVERED_APPS_FILE.exists():
            try:
                with open(DISCOVERED_APPS_FILE, 'r', encoding='utf-8') as f:
                    self.discovered_apps = json.load(f)
            except json.JSONDecodeError:
                self.discovered_apps = []
        print(f"Loaded {len(self.discovered_apps)} discovered apps")
    
    def _save_discovered_apps(self):
        """Save discovered apps to JSON file"""
        with open(DISCOVERED_APPS_FILE, 'w', encoding='utf-8') as f:
            json.dump(self.discovered_apps, f, indent=2, ensure_ascii=False)
    
    def _clear_discovered_apps(self):
        """Clear discovered apps for fresh discovery"""
        self.discovered_apps = []
        self._save_discovered_apps()
        print("Cleared discovered apps for fresh discovery")
    
    async def _setup_browser(self):
        """Setup browser with stealth configuration"""
        playwright = await async_playwright().start()
        
        # Launch browser with stealth settings - maximized window
        self.browser = await playwright.chromium.launch(
            headless=False,  # Set to True for production
            args=[
                '--start-maximized',
                '--disable-blink-features=AutomationControlled',
                '--disable-dev-shm-usage',
                '--no-sandbox',
                '--disable-setuid-sandbox',
                '--disable-web-security',
                '--disable-features=IsolateOrigins,site-per-process',
            ]
        )
        
        # Create context with no_viewport to allow maximized browser
        context = await self.browser.new_context(
            no_viewport=True,  # Use browser's native window size (maximized)
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
            locale='en-US',
            timezone_id='America/New_York',
        )
        
        # Add stealth scripts
        await context.add_init_script("""
            // Remove webdriver property
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });
            
            // Mock plugins
            Object.defineProperty(navigator, 'plugins', {
                get: () => [1, 2, 3, 4, 5]
            });
            
            // Mock languages
            Object.defineProperty(navigator, 'languages', {
                get: () => ['en-US', 'en']
            });
            
            // Override permissions
            const originalQuery = window.navigator.permissions.query;
            window.navigator.permissions.query = (parameters) => (
                parameters.name === 'notifications' ?
                    Promise.resolve({ state: Notification.permission }) :
                    originalQuery(parameters)
            );
        """)
        
        self.page = await context.new_page()
        print("Browser setup complete with stealth configuration")
    
    async def _close_browser(self):
        """Close browser safely"""
        try:
            if self.browser:
                await self.browser.close()
                print("Browser closed")
        except Exception as e:
            print(f"Browser already closed or error closing: {e}")
    
    async def _polite_delay(self):
        """Add a polite delay between requests - human-like behavior"""
        delay = random.uniform(MIN_DELAY, MAX_DELAY)
        print(f"Waiting {delay:.2f} seconds...")
        await asyncio.sleep(delay)
    
    async def _human_like_cooldown(self):
        """Add human-like cooldown with random variance"""
        # Base cooldown + random variance to appear more human
        cooldown = APP_CRAWL_COOLDOWN + random.uniform(0, APP_COOLDOWN_VARIANCE)
        print(f"  ⏳ Human-like cooldown: waiting {cooldown:.1f} seconds before next app...")
        await asyncio.sleep(cooldown)
        
        # Occasionally add extra "thinking" time (10% chance)
        if random.random() < 0.1:
            extra_wait = random.uniform(2, 5)
            print(f"  💭 Taking a brief pause... ({extra_wait:.1f}s)")
            await asyncio.sleep(extra_wait)
    
    async def _simulate_human_scroll(self):
        """Simulate human-like scrolling behavior on the page"""
        try:
            # Random small scrolls to simulate reading
            for _ in range(random.randint(1, 3)):
                scroll_amount = random.randint(100, 300)
                await self.page.evaluate(f'window.scrollBy(0, {scroll_amount})')
                await asyncio.sleep(random.uniform(0.5, 1.5))
            
            # Scroll back up a bit sometimes
            if random.random() < 0.3:
                await self.page.evaluate(f'window.scrollBy(0, -{random.randint(50, 150)})')
                await asyncio.sleep(random.uniform(0.3, 0.8))
        except Exception:
            pass  # Ignore scroll errors
    
    async def _random_mouse_movement(self):
        """Simulate random mouse movements to appear human"""
        try:
            # Get viewport size
            viewport = await self.page.evaluate('({w: window.innerWidth, h: window.innerHeight})')
            
            # Move mouse to random positions
            for _ in range(random.randint(1, 2)):
                x = random.randint(100, min(viewport.get('w', 800) - 100, 1200))
                y = random.randint(100, min(viewport.get('h', 600) - 100, 700))
                await self.page.mouse.move(x, y)
                await asyncio.sleep(random.uniform(0.1, 0.3))
        except Exception:
            pass  # Ignore mouse movement errors
    
    def _setup_google_sheets(self):
        """Setup Google Sheets connection"""
        try:
            if not CREDENTIALS_FILE.exists():
                print(f"Warning: Credentials file not found at {CREDENTIALS_FILE}")
                print("Google Sheets integration will be skipped")
                return False
            
            scopes = [
                'https://www.googleapis.com/auth/spreadsheets',
                'https://www.googleapis.com/auth/drive'
            ]
            
            creds = Credentials.from_service_account_file(
                CREDENTIALS_FILE, scopes=scopes
            )
            
            gc = gspread.authorize(creds)
            spreadsheet = gc.open_by_key(GOOGLE_SHEET_ID)
            
            try:
                self.google_sheet = spreadsheet.worksheet(SHEET_NAME)
            except gspread.WorksheetNotFound:
                self.google_sheet = spreadsheet.add_worksheet(
                    title=SHEET_NAME, rows=1000, cols=25
                )
                # Add headers
                headers = [
                    'App Name', 'Developer', 'Rating', 'Reviews Count',
                    'Category', 'Short Description', 'Overview', 'URL', 'Icon URL',
                    'Install Count', 'Works With', 'Pricing', 'Last Updated',
                    'Developer Website', 'Privacy Policy', 'Support URL', 'User Reviews', 'Crawled At'
                ]
                self.google_sheet.update('A1:R1', [headers])
            
            print("Google Sheets connection established")
            return True
        except Exception as e:
            print(f"Error setting up Google Sheets: {e}")
            return False
    
    async def discovery_phase(self):
        """
        Discovery Phase:
        - Clear discoverdApp.json
        - Visit each category page in marketplace
        - Discover apps with their categories
        - Skip already crawled links
        - Save to discoverdApp.json
        """
        print("\n" + "="*50)
        print("STARTING DISCOVERY PHASE")
        print("="*50 + "\n")
        
        # Clear discovered apps for fresh discovery
        self._clear_discovered_apps()
        
        await self._setup_browser()
        
        try:
            discovered_count = 0
            
            # Browse through each category page
            for category_slug in MARKETPLACE_CATEGORIES:
                if discovered_count >= TARGET_DISCOVERY_COUNT:
                    break
                
                # Convert slug to readable category name
                category_name = category_slug.replace('-', ' ').title()
                if category_slug == 'security-it':
                    category_name = 'Security & IT'
                elif category_slug == 'social-entertainment':
                    category_name = 'Social & Entertainment'
                
                category_url = f"{BASE_URL}/category/{category_slug}"
                print(f"\n📂 Browsing category: {category_name}")
                print(f"   URL: {category_url}")
                
                try:
                    await self.page.goto(category_url, wait_until='domcontentloaded', timeout=90000)
                    await asyncio.sleep(4)  # Wait for dynamic content
                    await self._polite_delay()
                    
                    scroll_attempts = 0
                    max_scroll_attempts = 5  # Limit scrolls per category
                    prev_count = discovered_count
                    
                    while discovered_count < TARGET_DISCOVERY_COUNT and scroll_attempts < max_scroll_attempts:
                        # Find app cards on the page
                        app_cards = await self.page.query_selector_all('a[href*="/marketplace/app/"]')
                        
                        for card in app_cards:
                            if discovered_count >= TARGET_DISCOVERY_COUNT:
                                break
                            
                            try:
                                href = await card.get_attribute('href')
                                if not href:
                                    continue
                                
                                # Make full URL
                                if href.startswith('/'):
                                    full_url = f"https://workspace.google.com{href}"
                                elif href.startswith('./'):
                                    full_url = f"https://workspace.google.com{href[1:]}"
                                elif href.startswith('http'):
                                    full_url = href
                                else:
                                    full_url = f"https://workspace.google.com/marketplace/{href}"
                                
                                # Skip if already crawled
                                if full_url in self.crawled_links:
                                    continue
                                
                                # Skip if already discovered
                                if any(app['url'] == full_url for app in self.discovered_apps):
                                    continue
                                
                                # Get app name from card - try multiple selectors
                                app_name = ""
                                name_selectors = [
                                    '.M0atNd',  # Main app name class in marketplace
                                    'div.M0atNd',
                                    '.nrKJWc .M0atNd',
                                    'div[role="heading"]',
                                    'h3',
                                    '.app-name',
                                    '.Auvtyb',
                                    '.xwSj1e',
                                    'span[itemprop="name"]',
                                ]
                                for selector in name_selectors:
                                    try:
                                        name_element = await card.query_selector(selector)
                                        if name_element:
                                            name_text = await name_element.inner_text()
                                            if name_text and name_text.strip():
                                                app_name = name_text.strip()
                                                break
                                    except:
                                        continue
                                
                                # Skip if no name found (don't use fallback)
                                if not app_name:
                                    continue
                                
                                # Add to discovered apps WITH CATEGORY
                                app_data = {
                                    'url': full_url,
                                    'name': app_name.strip(),
                                    'category': category_name,  # Store the category from the page we found it on
                                    'crawled': False,
                                    'discovered_at': datetime.now().isoformat()
                                }
                                
                                self.discovered_apps.append(app_data)
                                discovered_count += 1
                                print(f"  Discovered ({discovered_count}/{TARGET_DISCOVERY_COUNT}): {app_name.strip()} [{category_name}]")
                                
                            except Exception as e:
                                continue
                        
                        # Scroll to load more apps if we found new ones
                        if discovered_count > prev_count and discovered_count < TARGET_DISCOVERY_COUNT:
                            prev_count = discovered_count
                            scroll_amount = random.randint(600, 1200)
                            await self.page.evaluate(f'window.scrollBy(0, {scroll_amount})')
                            await self._simulate_human_scroll()
                            await asyncio.sleep(random.uniform(2, 4))
                            scroll_attempts += 1
                        else:
                            break  # No new apps found, move to next category
                    
                    # Human-like delay between categories
                    if discovered_count < TARGET_DISCOVERY_COUNT:
                        await self._polite_delay()
                        
                except Exception as e:
                    print(f"  Error browsing category {category_name}: {e}")
                    continue
            
            # Save discovered apps
            self._save_discovered_apps()
            print(f"\n✅ Discovery complete. Found {len(self.discovered_apps)} new apps to crawl")
            
        finally:
            await self._close_browser()
        
        # If we discovered apps, start crawling
        if self.discovered_apps:
            await self.crawling_phase()
    
    async def crawling_phase(self):
        """
        Crawling Phase:
        - Check for uncrawled apps in discoverdApp.json
        - Crawl in batches of 10
        - Save to output folder, Google Sheets, crawledLink.txt
        - Update crawled status in discoverdApp.json
        """
        print("\n" + "="*50)
        print("STARTING CRAWLING PHASE")
        print("="*50 + "\n")
        
        # Get uncrawled apps (filter out invalid entries with empty URLs)
        uncrawled_apps = [
            app for app in self.discovered_apps 
            if not app.get('crawled', False) and app.get('url', '').strip()
        ]
        
        if not uncrawled_apps:
            print("No valid uncrawled apps found. Starting discovery phase...")
            await self.discovery_phase()
            return
        
        print(f"Found {len(uncrawled_apps)} apps to crawl")
        
        # Setup Google Sheets
        sheets_enabled = self._setup_google_sheets()
        
        await self._setup_browser()
        
        try:
            batch_num = 0
            
            while uncrawled_apps:
                # Get next batch
                batch = uncrawled_apps[:BATCH_SIZE]
                uncrawled_apps = uncrawled_apps[BATCH_SIZE:]
                batch_num += 1
                
                print(f"\n--- Processing Batch {batch_num} ({len(batch)} apps) ---\n")
                
                crawled_data = []
                
                for idx, app in enumerate(batch):
                    try:
                        print(f"Crawling: {app['name']} - {app['url']}")
                        
                        # Navigate to app page
                        await self.page.goto(app['url'], wait_until='domcontentloaded', timeout=90000)
                        await asyncio.sleep(3)  # Wait for dynamic content
                        
                        # Simulate human behavior - scroll and mouse movements
                        await self._simulate_human_scroll()
                        await self._random_mouse_movement()
                        await self._polite_delay()
                        
                        # Extract app details
                        app_data = await self._extract_app_details(app['url'])
                        
                        if app_data:
                            # Use category from discovery if available (more accurate)
                            if app.get('category') and app['category'] != 'For Google Apps':
                                app_data['category'] = app['category']
                            
                            crawled_data.append(app_data)
                            
                            # Update discovered apps
                            for discovered_app in self.discovered_apps:
                                if discovered_app['url'] == app['url']:
                                    discovered_app['crawled'] = True
                                    break
                            
                            # Save crawled link
                            self._save_crawled_link(app['url'])
                            
                            print(f"  ✓ Successfully crawled: {app_data.get('name', 'Unknown')} [{app_data.get('category', 'N/A')}]")
                        
                        # Human-like cooldown between app crawls
                        if idx < len(batch) - 1:  # Don't wait after last app in batch
                            await self._human_like_cooldown()
                        
                    except Exception as e:
                        print(f"  ✗ Error crawling {app['name']}: {e}")
                        # Even on error, wait a bit before next attempt
                        await asyncio.sleep(random.uniform(3, 6))
                        continue
                
                # Save batch results
                if crawled_data:
                    # Save to output folder
                    self._save_batch_to_file(crawled_data, batch_num)
                    
                    # Save to Google Sheets
                    if sheets_enabled:
                        self._save_batch_to_sheets(crawled_data)
                    
                    # Update discovered apps file
                    self._save_discovered_apps()
                    
                    print(f"\nBatch {batch_num} complete. Saved {len(crawled_data)} apps.")
                
                # Polite delay between batches - longer break like a human taking a rest
                if uncrawled_apps:
                    batch_break = random.uniform(10, 20)
                    print(f"☕ Taking a break between batches... ({batch_break:.1f}s)")
                    await asyncio.sleep(batch_break)
            
        finally:
            await self._close_browser()
        
        print("\n" + "="*50)
        print("CRAWLING PHASE COMPLETE")
        print("="*50 + "\n")
        
        # Reload discovered apps from file to get latest state
        self._load_discovered_apps()
        
        # Check if we need to discover more (filter out invalid entries with empty URLs)
        remaining_uncrawled = [
            app for app in self.discovered_apps 
            if not app.get('crawled', False) and app.get('url', '').strip()
        ]
        print(f"Checking for remaining uncrawled apps: {len(remaining_uncrawled)} found")
        
        if not remaining_uncrawled:
            print("All discovered apps have been crawled. Starting new discovery...")
            await self.discovery_phase()
    
    async def _extract_app_details(self, url: str) -> Optional[Dict]:
        """Extract app details from the app page using CSS selectors based on actual page structure"""
        try:
            app_data = {
                'url': url,
                'crawled_at': datetime.now().isoformat()
            }
            
            # Wait for page to fully load
            await self.page.wait_for_load_state('load')
            await asyncio.sleep(3)  # Extra wait for dynamic content to render
            
            # Try to click "Read more" button to expand the overview section
            try:
                read_more_btn = await self.page.query_selector('button[jsname="fNRgme"]')
                if read_more_btn:
                    is_visible = await read_more_btn.is_visible()
                    if is_visible:
                        await read_more_btn.click()
                        await asyncio.sleep(0.5)  # Wait for expansion
            except Exception:
                pass  # Ignore if button not found or clickable
            
            # Use JavaScript to extract all data using specific selectors from the page structure
            extracted = await self.page.evaluate('''() => {
                const data = {};
                
                // App Name - from itemprop="name" span with class BfHp9b
                const nameEl = document.querySelector('span[itemprop="name"].BfHp9b');
                if (nameEl) data.name = nameEl.innerText.trim();
                
                // Fallback to page title
                if (!data.name) {
                    const title = document.title;
                    if (title) data.name = title.split(' - ')[0].trim();
                }
                
                // Short description - from .kmwdk class
                const shortDescEl = document.querySelector('.kmwdk');
                if (shortDescEl) data.short_description = shortDescEl.innerText.trim();
                
                // Overview/Full description - from pre.nGA4ed inside .NJ5RBb (the Overview section)
                // First try the specific Overview section container
                const overviewContainer = document.querySelector('.u5Rqec');
                if (overviewContainer) {
                    const overviewTitle = overviewContainer.querySelector('.QGRhGc');
                    if (overviewTitle && overviewTitle.innerText.toLowerCase().includes('overview')) {
                        const overviewContent = overviewContainer.querySelector('.NJ5RBb pre.nGA4ed');
                        if (overviewContent) {
                            data.overview = overviewContent.innerText.trim();
                            data.description = data.overview;
                        }
                    }
                }
                
                // Fallback: direct selector for description
                if (!data.description) {
                    const fullDescEl = document.querySelector('.NJ5RBb pre.nGA4ed');
                    if (fullDescEl) {
                        data.description = fullDescEl.innerText.trim();
                        data.overview = data.description;
                    } else if (shortDescEl) {
                        data.description = shortDescEl.innerText.trim();
                    }
                }
                
                // Also try jsname="oUEjS" container
                if (!data.overview) {
                    const oUEjSContainer = document.querySelector('[jsname="oUEjS"]');
                    if (oUEjSContainer) {
                        const preEl = oUEjSContainer.querySelector('pre.nGA4ed');
                        if (preEl) {
                            data.overview = preEl.innerText.trim();
                            if (!data.description) data.description = data.overview;
                        }
                    }
                }
                
                // Developer - get the actual developer name (not URL)
                const devContainer = document.querySelector('.L6OhW');
                if (devContainer) {
                    // Try to get text content first (developer name)
                    const devLink = devContainer.querySelector('a');
                    if (devLink) {
                        // Get visible text, remove any icon text
                        let devText = devLink.innerText.replace(/open_in_new/gi, '').trim();
                        // If the text is a URL, try to get just the domain name
                        if (devText.startsWith('http')) {
                            try {
                                const url = new URL(devText);
                                devText = url.hostname.replace('www.', '');
                            } catch(e) {}
                        }
                        data.developer = devText;
                        // Also store the href as developer_website if it's a URL
                        const href = devLink.getAttribute('href');
                        if (href && href.startsWith('http')) {
                            data.developer_website = href;
                        }
                    } else {
                        // Fallback to tooltip
                        const devTooltip = devContainer.querySelector('[data-tooltip]');
                        if (devTooltip) {
                            let tooltip = devTooltip.getAttribute('data-tooltip');
                            // If tooltip is a URL, extract domain
                            if (tooltip && tooltip.startsWith('http')) {
                                try {
                                    const url = new URL(tooltip);
                                    data.developer = url.hostname.replace('www.', '');
                                    data.developer_website = tooltip;
                                } catch(e) {
                                    data.developer = tooltip;
                                }
                            } else {
                                data.developer = tooltip || devTooltip.innerText.trim();
                            }
                        }
                    }
                }
                
                // Listing updated date - from .bVxKXd
                const updatedEl = document.querySelector('.bVxKXd');
                if (updatedEl) {
                    const text = updatedEl.innerText;
                    const match = text.match(/Listing updated:\s*(.+)/);
                    if (match) data.last_updated = match[1].trim();
                }
                
                // Rating - from meta itemprop="ratingValue" or aria-label
                const ratingMeta = document.querySelector('meta[itemprop="ratingValue"]');
                if (ratingMeta) {
                    data.rating = ratingMeta.getAttribute('content');
                } else {
                    // Try aria-label approach
                    const ratingEl = document.querySelector('[aria-label*="Average rating"]');
                    if (ratingEl) {
                        const label = ratingEl.getAttribute('aria-label');
                        const match = label && label.match(/(\d+\.?\d*)\s*out of 5/);
                        if (match) data.rating = match[1];
                    }
                }
                
                // Reviews count - from span itemprop="ratingCount"
                const reviewsEl = document.querySelector('span[itemprop="ratingCount"]');
                if (reviewsEl) {
                    data.reviews_count = reviewsEl.innerText.trim().replace(/,/g, '');
                }
                
                // Category - try multiple approaches to find actual category
                // Method 1: Look for category links in breadcrumb or navigation
                const categoryLink = document.querySelector('a[href*="/marketplace/category/"]');
                if (categoryLink) {
                    data.category = categoryLink.innerText.trim();
                }
                
                // Method 2: Look for category badges/chips with specific classes
                if (!data.category) {
                    const categoryChip = document.querySelector('.YhDNZ, .WJRdfe, .category-chip, [data-category]');
                    if (categoryChip) {
                        data.category = categoryChip.innerText.trim();
                    }
                }
                
                // Method 3: Look for category in "Additional information" section
                if (!data.category) {
                    const additionalInfo = document.querySelectorAll('.xwcR9d, .additional-info');
                    additionalInfo.forEach(section => {
                        const text = section.innerText;
                        if (text.toLowerCase().includes('category')) {
                            const lines = text.split('\\n');
                            for (const line of lines) {
                                if (line.toLowerCase().includes('category')) {
                                    const parts = line.split(':');
                                    if (parts.length > 1) {
                                        data.category = parts[1].trim();
                                        break;
                                    }
                                }
                            }
                        }
                    });
                }
                
                // Method 4: Extract from URL path (e.g., /marketplace/category/project-management/)
                if (!data.category) {
                    const categoryLinks = document.querySelectorAll('a[href*="category"]');
                    categoryLinks.forEach(link => {
                        const href = link.getAttribute('href');
                        if (href && href.includes('/marketplace/category/')) {
                            const catMatch = href.match(/\/category\/([^\/\?]+)/);
                            if (catMatch) {
                                // Convert slug to readable format (e.g., "project-management" -> "Project Management")
                                data.category = catMatch[1].split('-').map(w => w.charAt(0).toUpperCase() + w.slice(1)).join(' ');
                            }
                        }
                    });
                }
                
                // Method 5: Fallback to meta tag (usually "For Google Apps")
                if (!data.category) {
                    const categoryMeta = document.querySelector('meta[itemprop="applicationCategory"]');
                    if (categoryMeta) {
                        data.category = categoryMeta.getAttribute('content');
                    }
                }
                
                // Icon URL - from img.TS9dEf with jsname="BRD4gf"
                const iconEl = document.querySelector('img.TS9dEf[jsname="BRD4gf"]');
                if (iconEl && iconEl.src) {
                    data.icon_url = iconEl.src;
                } else {
                    // Fallback to first googleusercontent image
                    const fallbackIcon = document.querySelector('img[src*="lh3.googleusercontent"]');
                    if (fallbackIcon) data.icon_url = fallbackIcon.src;
                }
                
                // Install count - from .EqjhYe div with aria-label containing "users"
                const installEl = document.querySelector('.EqjhYe div[aria-label*="users"]');
                if (installEl) {
                    const label = installEl.getAttribute('aria-label');
                    const match = label && label.match(/([\d,]+[MKB]?\+?)/);
                    if (match) data.install_count = match[1];
                }
                // Also try text content
                if (!data.install_count) {
                    const installContainer = document.querySelector('.EqjhYe');
                    if (installContainer) {
                        const text = installContainer.innerText;
                        const match = text.match(/([\d,]+[MKB]?\+?)/);
                        if (match) data.install_count = match[1];
                    }
                }
                
                // Works with - collect from .pBzYke tooltips (deduplicated)
                const worksWithContainer = document.querySelector('.pBzYke');
                if (worksWithContainer) {
                    const worksWithSet = new Set();  // Use Set to auto-dedupe
                    const tooltips = worksWithContainer.querySelectorAll('[data-tooltip]');
                    tooltips.forEach(el => {
                        const tooltip = el.getAttribute('data-tooltip');
                        if (tooltip && tooltip.toLowerCase().includes('works with')) {
                            const match = tooltip.match(/works with ([\w\s]+)$/i);
                            if (match) worksWithSet.add(match[1].trim());
                        }
                    });
                    // Also check aria-labels
                    const ariaEls = worksWithContainer.querySelectorAll('[aria-label*="works with"]');
                    ariaEls.forEach(el => {
                        const label = el.getAttribute('aria-label');
                        const match = label && label.match(/works with ([\w\s]+)$/i);
                        if (match) worksWithSet.add(match[1].trim());
                    });
                    // Also try to get actual product names from the container
                    const productLabels = worksWithContainer.querySelectorAll('.qpnx6e, .tPVDGb');
                    productLabels.forEach(el => {
                        const text = el.innerText.trim();
                        if (text && !text.toLowerCase().includes('works with')) {
                            worksWithSet.add(text);
                        }
                    });
                    if (worksWithSet.size > 0) data.works_with = Array.from(worksWithSet).join(', ');
                }
                
                // Pricing - from Additional information section
                const pricingEl = document.querySelector('.TqR3je .P0vMD');
                if (pricingEl) {
                    data.pricing = pricingEl.innerText.trim();
                }
                
                // Developer website - from developer info section
                const devInfoLinks = document.querySelectorAll('.TqR3je a[target="_blank"]');
                devInfoLinks.forEach(link => {
                    const href = link.getAttribute('href');
                    const parent = link.closest('.LyKiHf');
                    if (parent) {
                        const label = parent.querySelector('.Fejld');
                        if (label) {
                            const labelText = label.innerText.toLowerCase();
                            if (labelText.includes('developer') && href) {
                                data.developer_website = href;
                            } else if (labelText.includes('privacy') && href) {
                                data.privacy_policy_url = href;
                            } else if (labelText.includes('terms') && href) {
                                data.terms_of_service_url = href;
                            } else if (labelText.includes('support') && href) {
                                data.support_url = href;
                            }
                        }
                    }
                });
                
                return data;
            }''')
            
            # Merge extracted data
            app_data.update(extracted)
            
            # Click Reviews tab and extract reviews
            try:
                # Find and click the Reviews tab/button using exact selectors from actual page
                reviews_tab = await self.page.query_selector('#reviewsTab')
                
                if not reviews_tab:
                    # Try alternative selectors
                    reviews_tab = await self.page.query_selector('button.VfPpkd-AznF2e[role="tab"]:has-text("Reviews")')
                if not reviews_tab:
                    reviews_tab = await self.page.query_selector('[role="tab"]:has-text("Reviews")')
                
                if reviews_tab:
                    is_visible = await reviews_tab.is_visible()
                    if is_visible:
                        print(f"    Found Reviews tab, clicking...")
                        await reviews_tab.click()
                        await asyncio.sleep(3)  # Wait for reviews to load
                        
                        # Scroll to load more reviews
                        for _ in range(5):
                            await self.page.evaluate('window.scrollBy(0, 400)')
                            await asyncio.sleep(0.5)
                        
                        # Extract reviews using actual selectors from the page
                        reviews_data = await self.page.evaluate('''() => {
                            const reviews = [];
                            
                            // Review containers - .mJsQBe is the main review container class
                            const reviewContainers = document.querySelectorAll('.mJsQBe');
                            
                            reviewContainers.forEach((container, index) => {
                                if (index >= 30) return;  // Limit to 30 reviews
                                
                                const review = {};
                                
                                // Reviewer name - .iLLAJe class
                                const nameEl = container.querySelector('.iLLAJe');
                                if (nameEl) review.reviewer = nameEl.innerText.trim();
                                
                                // Review rating - .b479ib with aria-label containing "User Rating"
                                const ratingEl = container.querySelector('.b479ib[aria-label*="User Rating"], .b479ib[aria-label*="star"]');
                                if (ratingEl) {
                                    const label = ratingEl.getAttribute('aria-label') || '';
                                    const match = label.match(/(\d+)/);
                                    if (match) review.rating = match[1];
                                }
                                
                                // Review date - .wzBhKb class
                                const dateEl = container.querySelector('.wzBhKb');
                                if (dateEl) review.date = dateEl.innerText.trim();
                                
                                // Review text - .bR5MYb class
                                const textEl = container.querySelector('.bR5MYb');
                                if (textEl) review.text = textEl.innerText.trim();
                                
                                // Only add if we have some content
                                if (review.text || review.reviewer) {
                                    reviews.push(review);
                                }
                            });
                            
                            return reviews;
                        }''')
                        
                        if reviews_data and len(reviews_data) > 0:
                            # Format reviews as JSON string for the column
                            app_data['user_reviews'] = json.dumps(reviews_data, ensure_ascii=False)
                            print(f"    Collected {len(reviews_data)} reviews")
                        else:
                            print(f"    No reviews found on page")
                            app_data['user_reviews'] = ''
                    else:
                        print(f"    Reviews tab not visible")
                        app_data['user_reviews'] = ''
                else:
                    print(f"    Reviews tab not found")
                    app_data['user_reviews'] = ''
            except Exception as e:
                print(f"    Warning: Could not extract reviews: {e}")
                app_data['user_reviews'] = ''
            
            # Fallback: Get page title as last resort for name
            if not app_data.get('name'):
                title = await self.page.title()
                if title:
                    app_data['name'] = title.split(' - ')[0].strip()
            
            # Debug: Print what we found
            overview_len = len(app_data.get('overview', '')) if app_data.get('overview') else 0
            print(f"    Extracted: name={app_data.get('name', 'N/A')}, dev={app_data.get('developer', 'N/A')}, rating={app_data.get('rating', 'N/A')}, reviews={app_data.get('reviews_count', 'N/A')}, installs={app_data.get('install_count', 'N/A')}, overview={overview_len} chars")
            
            return app_data
            
        except Exception as e:
            print(f"Error extracting app details: {e}")
            return None
    
    async def _extract_app_details_old(self, url: str) -> Optional[Dict]:
        """Old extraction method - kept as backup"""
        try:
            app_data = {
                'url': url,
                'crawled_at': datetime.now().isoformat()
            }
            
            # Icon URL
            icon_selectors = [
                'img[itemprop="image"]',
                '.app-icon img',
                'img.app-logo'
            ]
            for selector in icon_selectors:
                element = await self.page.query_selector(selector)
                if element:
                    app_data['icon_url'] = await element.get_attribute('src')
                    break
            
            # Install Count
            install_selectors = [
                '[itemprop="interactionCount"]',
                '.install-count',
                '.users'
            ]
            for selector in install_selectors:
                element = await self.page.query_selector(selector)
                if element:
                    text = await element.get_attribute('content') or await element.inner_text()
                    app_data['install_count'] = text.strip() if text else ''
                    break
            
            return app_data
            
        except Exception as e:
            print(f"Error extracting app details: {e}")
            return None
    
    def _save_batch_to_file(self, data: List[Dict], batch_num: int):
        """Save batch data to output folder"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = OUTPUT_DIR / f"batch_{batch_num}_{timestamp}.json"
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        print(f"Saved batch to {filename}")
    
    def _save_batch_to_sheets(self, data: List[Dict]):
        """Save batch data to Google Sheets"""
        if not self.google_sheet:
            return
        
        try:
            rows = []
            for app in data:
                # Convert rating to float, reviews_count to int to avoid text formatting issues
                rating = app.get('rating', '')
                if rating:
                    try:
                        rating = float(rating)
                    except (ValueError, TypeError):
                        rating = ''
                
                reviews_count = app.get('reviews_count', '')
                if reviews_count:
                    try:
                        reviews_count = int(str(reviews_count).replace(',', ''))
                    except (ValueError, TypeError):
                        reviews_count = ''
                
                row = [
                    app.get('name', ''),
                    app.get('developer', ''),
                    rating,
                    reviews_count,
                    app.get('category', ''),
                    app.get('short_description', '')[:500] if app.get('short_description') else '',  # Short desc
                    app.get('overview', '')[:5000] if app.get('overview') else (app.get('description', '')[:5000] if app.get('description') else ''),  # Full overview
                    app.get('url', ''),
                    app.get('icon_url', ''),
                    app.get('install_count', ''),
                    app.get('works_with', ''),
                    app.get('pricing', ''),
                    app.get('last_updated', ''),
                    app.get('developer_website', ''),
                    app.get('privacy_policy_url', ''),
                    app.get('support_url', ''),
                    app.get('user_reviews', '')[:50000] if app.get('user_reviews') else '',  # User reviews JSON
                    app.get('crawled_at', '')
                ]
                rows.append(row)
            
            # Find next empty row
            all_values = self.google_sheet.get_all_values()
            next_row = len(all_values) + 1
            
            # Append data with RAW input to ensure numbers are treated as numbers
            self.google_sheet.update(f'A{next_row}', rows, value_input_option='RAW')
            print(f"Saved {len(rows)} apps to Google Sheets")
            
        except Exception as e:
            print(f"Error saving to Google Sheets: {e}")
    
    async def run(self):
        """Main entry point - check state and continue appropriately"""
        # Check if there are valid uncrawled apps (filter out invalid entries with empty URLs)
        uncrawled_apps = [
            app for app in self.discovered_apps 
            if not app.get('crawled', False) and app.get('url', '').strip()
        ]
        
        if uncrawled_apps:
            print(f"Found {len(uncrawled_apps)} uncrawled apps. Resuming crawling phase...")
            await self.crawling_phase()
        else:
            print("No valid uncrawled apps. Starting discovery phase...")
            await self.discovery_phase()


async def main():
    """Main function"""
    print("\n" + "="*60)
    print("GOOGLE WORKSPACE MARKETPLACE CRAWLER")
    print("="*60 + "\n")
    
    crawler = GoogleWorkspaceCrawler()
    await crawler.run()


if __name__ == "__main__":
    asyncio.run(main())
