import asyncio
import httpx
import httpx2

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from app.agent_service import run_agent_turn

BASE_URL = "http://127.0.0.1:8000"


async def main():
    # Create a test user and obtain an authentication token.
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{BASE_URL}/api/eval/token",
            json={
                "diet": "veg",
                "allergens": [],
                "city": "Hyderabad",
                "budget": 500,
            },
        )
        response.raise_for_status()
        token = response.json()["token"]

    # Connect to the authenticated MCP server.
    http_client = httpx2.AsyncClient(
        headers={"Authorization": f"Bearer {token}"}
    )

    async with http_client:
        async with streamable_http_client(
            f"{BASE_URL}/mcp/",
            http_client=http_client,
        ) as (read_stream, write_stream):

            async with ClientSession(
                read_stream, write_stream
            ) as session:

                await session.initialize()

                print("MCP connection successful!")

                # Run the complete Gemini + MCP agent loop.
                agent_result = await run_agent_turn(
                    session,
                    "Find vegetarian restaurants in Hyderabad "
                    "with dishes under 500 rupees."
                )

                print("\nTwiggy Genie response:")
                print(agent_result["reply"])


if __name__ == "__main__":
    asyncio.run(main())
