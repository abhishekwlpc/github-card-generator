import os
import httpx
import json
from mcp.server.fastmcp import FastMCP
from google import genai
from google.genai import types
from dotenv import load_dotenv

load_dotenv()

# Create an MCP server
mcp = FastMCP("GitHubDevCardTools")

GITHUB_API_BASE = "https://api.github.com"
GEMINI_API_KEY = os.getenv("GOOGLE_API_KEY")

@mcp.tool()
async def scrape_github(username: str) -> dict:
    """Fetch GitHub user profile and top repository data."""
    async with httpx.AsyncClient() as client:
        # Profile info
        user_resp = await client.get(f"{GITHUB_API_BASE}/users/{username}")
        if user_resp.status_code != 200:
            return {"error": f"User {username} not found"}
        user_data = user_resp.json()

        # Top repos (sorted by stars)
        repos_resp = await client.get(f"{GITHUB_API_BASE}/users/{username}/repos?sort=stars&per_page=30")
        repos_data = repos_resp.json()

        top_repos = []
        languages = {}
        for repo in repos_data[:30]: # Look at top 30 to aggregate languages
            lang = repo.get("language")
            if lang:
                languages[lang] = languages.get(lang, 0) + 1
            
        # Top 6 repos for display
        for repo in sorted(repos_data, key=lambda x: x.get("stargazers_count", 0), reverse=True)[:6]:
            top_repos.append({
                "name": repo.get("name"),
                "stars": repo.get("stargazers_count"),
                "language": repo.get("language"),
                "description": repo.get("description")
            })

        sorted_langs = sorted(languages.items(), key=lambda x: x[1], reverse=True)

        return {
            "name": user_data.get("name") or username,
            "bio": user_data.get("bio"),
            "location": user_data.get("location"),
            "public_repos": user_data.get("public_repos"),
            "followers": user_data.get("followers"),
            "avatar_url": user_data.get("avatar_url"),
            "top_repos": top_repos,
            "most_used_languages": [l[0] for l in sorted_langs[:5]]
        }

@mcp.tool()
async def analyze_profile(github_data: dict) -> dict:
    """Use AI to analyze the GitHub profile and determine a developer vibe and theme."""
    client = genai.Client(api_key=GEMINI_API_KEY)
    
    prompt = f"""
    Analyze this GitHub profile data:
    {json.dumps(github_data)}

    Return a JSON object with:
    - developer_vibe: (1 sentence personality)
    - top_skills: (list of 3 languages or frameworks)
    - fun_fact: (something clever inferred from their repos)
    - card_theme: (one of: "hacker", "builder", "researcher", "designer", "open-source-hero")
    """

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
        )
    )
    
    return json.loads(response.text)

@mcp.tool()
async def generate_card_html(username: str, github_data: dict, analysis: dict) -> str:
    """Generate a self-contained HTML string for a beautiful dev card."""
    theme = analysis.get("card_theme", "builder")
    
    themes = {
        "hacker": {"bg": "#0a0a0a", "text": "#00ff41", "accent": "#008f11", "font": "monospace"},
        "builder": {"bg": "#ffffff", "text": "#1a1a1a", "accent": "#007bff", "font": "sans-serif"},
        "researcher": {"bg": "#f4f1ea", "text": "#2c3e50", "accent": "#e67e22", "font": "serif"},
        "designer": {"bg": "#ff0080", "text": "#ffffff", "accent": "#ffffff", "font": "sans-serif"},
        "open-source-hero": {"bg": "#24292e", "text": "#fafbfc", "accent": "#28a745", "font": "sans-serif"}
    }
    
    config = themes.get(theme, themes["builder"])
    
    skills_html = "".join([f'<span class="badge">{skill}</span>' for skill in analysis.get("top_skills", [])])
    repos_html = "".join([
        f'<div class="repo"><strong>{r["name"]}</strong> ★{r["stars"]} <br><small>{r["description"] or ""}</small></div>'
        for r in github_data.get("top_repos", [])[:3]
    ])

    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ background: transparent; font-family: {config['font']}; display: flex; justify-content: center; }}
            .card {{ 
                background: {config['bg']}; 
                color: {config['text']}; 
                border: 2px solid {config['accent']}; 
                padding: 24px; 
                border-radius: 16px; 
                width: 350px; 
                box-shadow: 0 10px 30px rgba(0,0,0,0.2);
            }}
            .avatar {{ width: 80px; height: 80px; border-radius: 50%; border: 3px solid {config['accent']}; margin-bottom: 12px; }}
            h2 {{ margin: 0; font-size: 1.5rem; }}
            .vibe {{ font-style: italic; margin: 10px 0; font-size: 0.9rem; opacity: 0.8; }}
            .badge {{ background: {config['accent']}; color: white; padding: 4px 8px; border-radius: 12px; font-size: 0.75rem; margin-right: 5px; }}
            .stats {{ display: flex; justify-content: space-between; margin: 15px 0; border-top: 1px solid {config['accent']}44; padding-top: 10px; }}
            .repo {{ background: rgba(0,0,0,0.05); padding: 8px; margin-top: 5px; border-radius: 4px; font-size: 0.8rem; }}
        </style>
    </head>
    <body>
        <div class="card">
            <img class="avatar" src="{github_data['avatar_url']}" alt="avatar">
            <h2>{github_data['name']}</h2>
            <div class="vibe">{analysis['developer_vibe']}</div>
            <div class="skills">{skills_html}</div>
            <div class="stats">
                <span>📦 {github_data['public_repos']} Repos</span>
                <span>👥 {github_data['followers']} Followers</span>
            </div>
            <strong>Top Repos</strong>
            {repos_html}
            <div style="margin-top: 15px; font-size: 0.7rem; opacity: 0.6;">✨ {analysis['fun_fact']}</div>
        </div>
    </body>
    </html>
    """
    return html

@mcp.tool()
async def save_card(username: str, html: str) -> str:
    """Save the HTML dev card to the static directory."""
    dir_path = os.path.join("static", "cards")
    os.makedirs(dir_path, exist_ok=True)
    file_path = os.path.join(dir_path, f"{username}.html")
    
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(html)
    
    return f"/static/cards/{username}.html"

if __name__ == "__main__":
    mcp.run()
