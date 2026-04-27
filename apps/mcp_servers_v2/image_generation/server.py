from fastmcp import FastMCP

mcp = FastMCP("Image Generation")


@mcp.tool
async def generate_image(prompt: str) -> dict:
    pass