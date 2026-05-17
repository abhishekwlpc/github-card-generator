import asyncio
import os
import json
from mcp_server import scrape_github, analyze_profile, generate_card_html, save_card

# Set environment variables for the test (Set these in your .env file or terminal)
# os.environ["GOOGLE_API_KEY"] = "YOUR_GOOGLE_API_KEY"
# os.environ["GITHUB_TOKEN"] = "YOUR_GITHUB_TOKEN"

async def test_end_to_end():
    username = "torvalds"
    print(f"--- Starting test for {username} ---")
    
    try:
        # 1. Scrape GitHub
        print("Step 1: Scraping GitHub...")
        github_data = await scrape_github(username)
        if "error" in github_data:
            print(f"FAILED Step 1: {github_data['error']}")
            return

        # 2. Analyze Profile
        print("Step 2: Analyzing Profile with Gemini...")
        analysis = await analyze_profile(github_data)
        
        # 3. Generate HTML
        print("Step 3: Generating HTML Card...")
        html = await generate_card_html(username, github_data, analysis)
        
        # 4. Results
        print("\n--- TEST RESULTS ---")
        print(f"Username: {username}")
        print(f"Card Theme: {analysis.get('card_theme')}")
        print(f"Developer Vibe: {analysis.get('developer_vibe')}")
        
        # Save card for verification
        url = await save_card(username, html)
        print(f"Card saved at: {url}")
        
    except Exception as e:
        print(f"AN ERROR OCCURRED: {str(e)}")

if __name__ == "__main__":
    asyncio.run(test_end_to_end())
