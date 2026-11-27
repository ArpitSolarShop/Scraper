# Scraper

This project is a boilerplate for scraping school data (like Name, Phone Number, and Location) from websites using Python. It uses `requests` to fetch the HTML pages and `BeautifulSoup` to parse and extract the relevant information. Finally, it uses `pandas` to export the extracted data into a CSV file.

## Setup

1. **Activate the Virtual Environment**:
   Before running the script, make sure to activate the Python virtual environment:
   ```bash
   source venv/bin/activate
   ```

2. **Install Dependencies** (if not already installed):
   ```bash
   pip install -r requirements.txt
   ```

## Usage

1. Open `scraper.py`.
2. Update the `TARGET_URL` variable with the actual URL of the website you want to scrape.
3. Update the CSS selectors in the `parse_schools` function based on the target website's HTML structure. (e.g. `school-card`, `school-name`, `school-phone`).
4. Run the scraper:
   ```bash
   python scraper.py
   ```

The scraped data will be saved to `schools_data.csv` in the root directory.

## Advanced Web Scraping
- If the website uses JavaScript to render its content dynamically, `requests` + `BeautifulSoup` might not be enough. In that case, you may need to install and use **Playwright** or **Selenium** to render the page first.
