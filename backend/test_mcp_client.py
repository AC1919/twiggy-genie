
import asyncio
import httpx
import httpx2

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


BASE_URL = "http://127.0.0.1:8000"


async def main():
    # Create an isolated test user and obtain its token.
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{BASE_URL}/api/eval/token",
            json={
                "diet": "veg",
                "allergens": [],
                "city": "Hyderabad",
                "budget": 500
            }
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
            http_client=http_client
        ) as (read_stream, write_stream):

            async with ClientSession(
                read_stream, write_stream
            ) as session:

                await session.initialize()
                result = await session.list_tools()

                print("\nMCP CONNECTION SUCCESSFUL!")
                print("\nAvailable tools:")

                for tool in result.tools:
                    print(f"- {tool.name}")

                print(f"\nTotal tools: {len(result.tools)}")


if __name__ == "__main__":
    asyncio.run(main())
