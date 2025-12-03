"""
Competitor Discovery Agent
A Python-based agent that discovers competitor product URLs using AI and web scraping.

Tech Stack:
- crawl4ai: For web scraping (AsyncWebCrawler)
- OpenAI: For intelligent product analysis
- Serper.dev: For Google search API
- asyncio: For concurrent I/O operations
"""

import asyncio
import json
import os
import sys
import io
from typing import List, Dict, Optional
from urllib.parse import urlparse

import requests
from crawl4ai import AsyncWebCrawler
from openai import OpenAI
from pydantic import BaseModel, Field, HttpUrl
from dotenv import load_dotenv

# Set environment variable for UTF-8 encoding
os.environ['PYTHONIOENCODING'] = 'utf-8'

# Reconfigure stdout/stderr to handle Unicode safely on Windows
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')


# ============================================================================
# Configuration & API Keys
# ============================================================================

# Load environment variables from .env file
load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "your-openai-api-key-here")
SERPER_API_KEY = os.getenv("SERPER_API_KEY", "your-serper-api-key-here")

# Initialize OpenAI client
openai_client = OpenAI(api_key=OPENAI_API_KEY)


# ============================================================================
# Pydantic Models for Data Validation
# ============================================================================

class ProductAnalysis(BaseModel):
    """Structured output from LLM analysis"""
    product_name: str = Field(description="The core product name")
    category: str = Field(description="The product category")
    search_queries: List[str] = Field(
        description="3 specific Google search queries to find competitors"
    )


class CompetitorResult(BaseModel):
    """Final competitor discovery result"""
    original_url: str
    product_name: str
    category: str
    competitor_urls: List[str] = Field(default_factory=list)
    verified_competitors: List[Dict[str, str]] = Field(default_factory=list)


# ============================================================================
# Phase 1: The Reader - Scrape Product Page
# ============================================================================

async def scrape_product(url: str) -> str:
    """
    Scrapes a product URL and extracts clean markdown content.

    Args:
        url: The product URL to scrape

    Returns:
        Clean markdown text of the page content
    """
    print(f"[Phase 1] Scraping product page: {url}")

    async with AsyncWebCrawler(verbose=False) as crawler:
        # Crawl the page and extract markdown
        result = await crawler.arun(url=url)

        if result.success:
            markdown_content = result.markdown
            print(f"[OK] Successfully scraped {len(markdown_content)} characters")
            return markdown_content
        else:
            raise Exception(f"Failed to scrape {url}: {result.error_message}")


# ============================================================================
# Phase 2: The Brain - Analyze Product with LLM
# ============================================================================

async def analyze_product(markdown_text: str, original_domain: str) -> ProductAnalysis:
    """
    Analyzes product markdown content using LLM to extract product info
    and generate competitor search queries.

    Args:
        markdown_text: The scraped markdown content
        original_domain: The domain to exclude from searches

    Returns:
        ProductAnalysis object with product details and search queries
    """
    print(f"\n[Phase 2] Analyzing product with LLM...")

    # Truncate markdown if too long (to save tokens)
    max_chars = 8000
    if len(markdown_text) > max_chars:
        markdown_text = markdown_text[:max_chars] + "..."

    # Craft the LLM prompt
    prompt = f"""
You are a product analysis expert. Analyze the following product page content and extract key information.

Product Page Content:
{markdown_text}

Tasks:
1. Identify the core product name
2. Determine the product category (e.g., "smartwatch", "running shoes", "laptop")
3. Generate exactly 3 specific Google search queries to find direct competitors

Search Query Requirements:
- Make queries specific and targeted
- Include variations like "[Product Name] alternatives", "best [Category] 2024", "top [Category] brands"
- MUST exclude the original domain: -site:{original_domain}
- Focus on finding direct brand competitors, not marketplaces

Return your response as a JSON object with this exact structure:
{{
    "product_name": "the product name",
    "category": "the category",
    "search_queries": ["query1", "query2", "query3"]
}}
"""

    try:
        # Call OpenAI API (async wrapped in sync - OpenAI SDK doesn't have async client for this)
        response = await asyncio.to_thread(
            openai_client.chat.completions.create,
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are a product analysis expert. Always respond with valid JSON."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            response_format={"type": "json_object"}
        )

        # Parse the JSON response
        result_json = json.loads(response.choices[0].message.content)
        analysis = ProductAnalysis(**result_json)

        print(f"[OK] Product identified: {analysis.product_name}")
        print(f"[OK] Category: {analysis.category}")
        print(f"[OK] Generated {len(analysis.search_queries)} search queries")

        return analysis

    except Exception as e:
        raise Exception(f"LLM analysis failed: {str(e)}")


# ============================================================================
# Phase 3: The Hunter - Find Competitors via Serper.dev
# ============================================================================

async def find_competitors(search_queries: List[str]) -> List[str]:
    """
    Uses Serper.dev API to search Google for competitor URLs.

    Args:
        search_queries: List of search queries from LLM

    Returns:
        Unique list of competitor URLs
    """
    print(f"\n[Phase 3] Searching for competitors...")

    all_urls = set()

    # Domains to filter out (social media and generic marketplaces)
    excluded_domains = {
        'instagram.com', 'pinterest.com', 'youtube.com', 'facebook.com',
        'twitter.com', 'linkedin.com', 'reddit.com', 'tiktok.com',
        'amazon.com', 'ebay.com', 'walmart.com', 'aliexpress.com',
        'etsy.com', 'wish.com'
    }

    # Serper API endpoint
    serper_url = "https://google.serper.dev/search"
    headers = {
        "X-API-KEY": SERPER_API_KEY,
        "Content-Type": "application/json"
    }

    for query in search_queries:
        print(f"  🔎 Searching: {query}")

        payload = {
            "q": query,
            "num": 10  # Get top 10 results per query
        }

        try:
            # Make synchronous request (wrap in thread for async)
            response = await asyncio.to_thread(
                requests.post,
                serper_url,
                headers=headers,
                json=payload
            )
            response.raise_for_status()
            data = response.json()

            # Extract organic results
            organic_results = data.get("organic", [])

            for result in organic_results:
                url = result.get("link")
                if url:
                    # Parse domain and filter
                    domain = urlparse(url).netloc.lower()

                    # Remove www. prefix for comparison
                    domain = domain.replace('www.', '')

                    # Check if domain is not in excluded list
                    if not any(excluded in domain for excluded in excluded_domains):
                        all_urls.add(url)

            print(f"    [OK] Found {len(organic_results)} results")

        except Exception as e:
            print(f"    [WARNING] Search failed for query '{query}': {str(e)}")
            continue

    competitor_urls = list(all_urls)
    print(f"[OK] Total unique competitor URLs found: {len(competitor_urls)}")

    return competitor_urls


# ============================================================================
# Phase 4: Extract Competitor Brands from Articles
# ============================================================================

async def extract_competitor_brands(
    article_urls: List[str],
    original_product: str,
    category: str
) -> List[str]:
    """
    Scrapes articles about competitors and extracts actual competitor brand names.

    Args:
        article_urls: List of article URLs that discuss competitors
        original_product: The original product name to exclude
        category: The product category

    Returns:
        List of competitor brand names
    """
    print(f"\n[Phase 4] Extracting competitor brands from articles...")

    all_content = []

    async with AsyncWebCrawler(verbose=False) as crawler:
        # Scrape top 5 articles
        results = await crawler.arun_many(urls=article_urls[:5])

        for result in results:
            if result.success and result.markdown:
                # Take first 3000 chars of each article
                all_content.append(result.markdown[:3000])

    if not all_content:
        print("  [WARNING] No articles could be scraped")
        return []

    # Combine all article content
    combined_content = "\n\n---\n\n".join(all_content)

    # Use LLM to extract competitor brand names
    prompt = f"""
You are analyzing articles about competitors in the {category} category.
Original product: {original_product}

Extract a list of competitor brand/product names mentioned in these articles.

Articles content:
{combined_content[:6000]}

Requirements:
- List ONLY direct competitor brands/products (not marketplaces, review sites, or the original product)
- Include only real products that compete with {original_product}
- Return brand names that have official websites
- Maximum 10 competitors

Return your response as a JSON object with this structure:
{{
    "competitors": ["Brand 1", "Brand 2", "Brand 3", ...]
}}
"""

    try:
        response = await asyncio.to_thread(
            openai_client.chat.completions.create,
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are a competitive intelligence expert. Always respond with valid JSON."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            response_format={"type": "json_object"}
        )

        result_json = json.loads(response.choices[0].message.content)
        competitor_brands = result_json.get("competitors", [])

        print(f"[OK] Extracted {len(competitor_brands)} competitor brands")
        for brand in competitor_brands:
            print(f"  - {brand}")

        return competitor_brands

    except Exception as e:
        print(f"  [WARNING] Failed to extract brands: {str(e)}")
        return []


# ============================================================================
# Phase 5: Find Official Competitor Websites
# ============================================================================

async def find_official_websites(
    competitor_brands: List[str],
    category: str
) -> List[Dict[str, str]]:
    """
    Searches for the official websites of competitor brands.

    Args:
        competitor_brands: List of competitor brand names
        category: Product category

    Returns:
        List of dicts with 'brand', 'url', and 'title'
    """
    print(f"\n[Phase 5] Finding official websites for competitors...")

    official_sites = []

    # Serper API endpoint
    serper_url = "https://google.serper.dev/search"
    headers = {
        "X-API-KEY": SERPER_API_KEY,
        "Content-Type": "application/json"
    }

    # Domains to exclude
    excluded_domains = {
        'instagram.com', 'pinterest.com', 'youtube.com', 'facebook.com',
        'twitter.com', 'linkedin.com', 'reddit.com', 'tiktok.com',
        'amazon.com', 'ebay.com', 'walmart.com', 'aliexpress.com',
        'wikipedia.org', 'wikihow.com'
    }

    for brand in competitor_brands:
        print(f"  [Searching] {brand}")

        # Search for official website
        payload = {
            "q": f"{brand} official website",
            "num": 3
        }

        try:
            response = await asyncio.to_thread(
                requests.post,
                serper_url,
                headers=headers,
                json=payload
            )
            response.raise_for_status()
            data = response.json()

            # Get first result that's not excluded
            organic_results = data.get("organic", [])

            for result in organic_results:
                url = result.get("link")
                title = result.get("title", "")

                if url:
                    domain = urlparse(url).netloc.lower().replace('www.', '')

                    # Check if domain is not in excluded list
                    if not any(excluded in domain for excluded in excluded_domains):
                        official_sites.append({
                            "brand": brand,
                            "url": url,
                            "title": title
                        })
                        print(f"    [OK] Found: {url}")
                        break  # Take first valid result for each brand

        except Exception as e:
            print(f"    [WARNING] Search failed for '{brand}': {str(e)}")
            continue

    print(f"[OK] Found {len(official_sites)} official competitor websites")
    return official_sites


# ============================================================================
# Main Orchestrator
# ============================================================================

async def discover_competitors(product_url: str) -> CompetitorResult:
    """
    Main orchestrator function that runs all 5 phases.

    Args:
        product_url: The original product URL to analyze

    Returns:
        CompetitorResult with all discovered competitors
    """
    print("=" * 80)
    print("COMPETITOR DISCOVERY AGENT STARTED")
    print("=" * 80)
    print(f"Target URL: {product_url}\n")

    # Extract domain for filtering
    original_domain = urlparse(product_url).netloc.replace('www.', '')

    try:
        # Phase 1: Scrape the product page
        markdown_content = await scrape_product(product_url)

        # Phase 2: Analyze with LLM
        analysis = await analyze_product(markdown_content, original_domain)

        # Phase 3: Find articles about competitors via search
        article_urls = await find_competitors(analysis.search_queries)

        # Phase 4: Extract competitor brand names from articles
        competitor_brands = await extract_competitor_brands(
            article_urls,
            analysis.product_name,
            analysis.category
        )

        # Phase 5: Find official websites for competitor brands
        verified_competitors = await find_official_websites(
            competitor_brands,
            analysis.category
        )

        # Build result
        result = CompetitorResult(
            original_url=product_url,
            product_name=analysis.product_name,
            category=analysis.category,
            competitor_urls=article_urls,  # Keep article URLs for reference
            verified_competitors=verified_competitors
        )

        print("\n" + "=" * 80)
        print("DISCOVERY COMPLETE")
        print("=" * 80)

        return result

    except Exception as e:
        print(f"\n[ERROR] Error during discovery: {str(e)}")
        raise


# ============================================================================
# Entry Point
# ============================================================================

async def main():
    """
    Main entry point for the script.
    """
    # Example product URL - replace with your target
    product_url = "https://www.apple.com/airpods-pro/"

    # Run the discovery agent
    result = await discover_competitors(product_url)

    # Display results
    print(f"\n[RESULTS]:")
    print(f"Product: {result.product_name}")
    print(f"Category: {result.category}")
    print(f"\nFound {len(result.competitor_urls)} competitor URLs:")

    for url in result.competitor_urls[:10]:  # Show first 10
        print(f"  - {url}")

    print(f"\nVerified Competitors ({len(result.verified_competitors)}):")
    for comp in result.verified_competitors[:10]:  # Show first 10
        print(f"  - {comp['title']}")
        print(f"    {comp['url']}")

    # Optionally save to JSON
    output_file = "competitor_results.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(result.model_dump(), f, indent=2, ensure_ascii=False)

    print(f"\nResults saved to: {output_file}")


if __name__ == "__main__":
    # Run the async main function
    asyncio.run(main())
