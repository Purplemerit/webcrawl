"""
Example usage of the Competitor Discovery Agent

This script demonstrates how to use the agent with different product URLs.
"""

import asyncio
from competitor_discovery_agent import discover_competitors


async def example_single_product():
    """
    Example: Discover competitors for a single product
    """
    print("=" * 80)
    print("EXAMPLE 1: Single Product Analysis")
    print("=" * 80)

    # Replace with your target product URL
    product_url = "https://www.apple.com/airpods-pro/"

    try:
        result = await discover_competitors(product_url)

        # Display summary
        print(f"\n📊 ANALYSIS SUMMARY")
        print(f"Product: {result.product_name}")
        print(f"Category: {result.category}")
        print(f"Total URLs Found: {len(result.competitor_urls)}")
        print(f"Verified Competitors: {len(result.verified_competitors)}")

        # Show top 5 verified competitors
        print(f"\n🏆 Top Verified Competitors:")
        for i, comp in enumerate(result.verified_competitors[:5], 1):
            print(f"{i}. {comp['title']}")
            print(f"   {comp['url']}\n")

    except Exception as e:
        print(f"❌ Error: {str(e)}")


async def example_multiple_products():
    """
    Example: Analyze multiple products in sequence
    """
    print("\n" + "=" * 80)
    print("EXAMPLE 2: Multiple Products Analysis")
    print("=" * 80)

    # List of product URLs to analyze
    product_urls = [
        "https://www.apple.com/airpods-pro/",
        "https://www.nike.com/t/air-max-90-mens-shoes-6n8jD5",
        # Add more URLs here
    ]

    all_results = []

    for url in product_urls:
        try:
            print(f"\n🔍 Analyzing: {url}")
            result = await discover_competitors(url)
            all_results.append(result)

            print(f"✅ Found {len(result.verified_competitors)} competitors for {result.product_name}")

        except Exception as e:
            print(f"⚠️ Failed to analyze {url}: {str(e)}")

    # Summary
    print(f"\n📊 BATCH SUMMARY")
    print(f"Total products analyzed: {len(all_results)}")
    for result in all_results:
        print(f"  - {result.product_name}: {len(result.verified_competitors)} competitors")


async def example_custom_processing():
    """
    Example: Custom processing of results
    """
    print("\n" + "=" * 80)
    print("EXAMPLE 3: Custom Result Processing")
    print("=" * 80)

    product_url = "https://www.apple.com/airpods-pro/"

    try:
        result = await discover_competitors(product_url)

        # Filter competitors by domain
        competitor_domains = {}
        for comp in result.verified_competitors:
            from urllib.parse import urlparse
            domain = urlparse(comp['url']).netloc.replace('www.', '')

            if domain not in competitor_domains:
                competitor_domains[domain] = []
            competitor_domains[domain].append(comp)

        # Display grouped by domain
        print(f"\n🌐 Competitors Grouped by Domain:")
        for domain, comps in competitor_domains.items():
            print(f"\n{domain}:")
            for comp in comps:
                print(f"  - {comp['title']}")

        # Export to custom format
        export_data = {
            "product": result.product_name,
            "category": result.category,
            "analysis_date": "2024-01-01",  # You can add datetime here
            "competitors": [
                {
                    "name": comp['title'],
                    "url": comp['url'],
                    "domain": urlparse(comp['url']).netloc
                }
                for comp in result.verified_competitors
            ]
        }

        # Save to custom JSON
        import json
        with open("custom_export.json", "w", encoding="utf-8") as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)

        print(f"\n💾 Custom export saved to: custom_export.json")

    except Exception as e:
        print(f"❌ Error: {str(e)}")


async def main():
    """
    Run all examples
    """
    # Choose which example to run:

    # Run single product example
    await example_single_product()

    # Uncomment to run multiple products example
    # await example_multiple_products()

    # Uncomment to run custom processing example
    # await example_custom_processing()


if __name__ == "__main__":
    asyncio.run(main())
