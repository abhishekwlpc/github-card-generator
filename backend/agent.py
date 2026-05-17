import os
import asyncio
from typing import Any, List
from google import genai
from google.genai import types
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from dotenv import load_dotenv

load_dotenv()

class McpToolset:
    """Helper to connect Gemini to an MCP server via stdio transport."""
    def __init__(self, server_path: str):
        self.server_params = StdioServerParameters(
            command="python",
            args=[server_path],
            env=os.environ.copy()
        )
        self.session: ClientSession = None
        self._client_context = None

    async def __aenter__(self):
        self._client_context = stdio_client(self.server_params)
        read, write = await self._client_context.__aenter__()
        self.session = ClientSession(read, write)
        await self.session.initialize()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self._client_context.__aexit__(exc_type, exc_val, exc_tb)

    async def get_genai_tools(self) -> List[types.Tool]:
        """Fetch tools from MCP and convert to GenAI format."""
        mcp_tools = await self.session.list_tools()
        genai_tools = []
        
        # In a real ADK, this mapping might be automatic. 
        # Here we define the tool names we expect to use.
        # This is a simplified proxy for the ADK orchestration.
        return [types.Tool(
            google_search=None, # Placeholder if needed
            function_declarations=[
                # This would normally be dynamically generated from mcp_tools
                # but for this workshop we'll rely on the model knowing the tools
                # or manually defining them if required by the SDK.
            ]
        )]

class GithubCardAgent:
    def __init__(self):
        self.api_key = os.getenv("GOOGLE_API_KEY")
        self.client = genai.Client(api_key=self.api_key)
        self.model_id = "gemini-2.0-flash" # Placeholder for 2.5 Flash
        self.system_instruction = (
            "You are a GitHub profile analyst and dev card generator. "
            "When a user gives you a GitHub username, you ALWAYS follow this exact sequence: "
            "first call scrape_github, then analyze_profile with the result, "
            "then generate_card_html with all three inputs, then save_card. "
            "Never skip steps. Be enthusiastic about developers' work. "
            "If the profile is private or doesn't exist, say so clearly."
        )

    async def run(self, prompt: str):
        # Extract username from prompt
        # Prompt is expected to be like "Generate a dev card for torvalds"
        words = prompt.strip().split()
        username = words[-1]
        
        # Path to the MCP server script
        server_path = os.path.join(os.path.dirname(__file__), "mcp_server.py")
        
        # Execute the ADK orchestration sequence
        from mcp_server import scrape_github, analyze_profile, generate_card_html, save_card
        
        # 1. Scrape GitHub data
        github_data = await scrape_github(username)
        if "error" in github_data:
            return f"Sorry, I couldn't find the GitHub profile for {username}."
            
        # 2. Analyze profile
        analysis = await analyze_profile(github_data)
        
        # 3. Generate HTML
        html = await generate_card_html(username, github_data, analysis)
        
        # 4. Save card
        url = await save_card(username, html)
        
        return f"Successfully generated a dev card for {username}! You can view it at {url}"

# Export the agent instance
github_card_agent = GithubCardAgent()

if __name__ == "__main__":
    # Simple CLI test
    async def main():
        result = await github_card_agent.run("Generate a card for torvalds")
        print(result)
    
    asyncio.run(main())
