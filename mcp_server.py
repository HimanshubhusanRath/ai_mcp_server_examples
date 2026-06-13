from mcp.server.fastmcp import FastMCP
import datetime
import httpx
import asyncio
import logging

#
# SET UP
#
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('mcp-server')

mcp = FastMCP("Utility MCP Server")

#
# Tool-1 : Get Current Date time
#
@mcp.tool()
def get_current_datetime() -> dict:
    """
    Returns current date, time, and timezone.
    Useful for answering time-related queries.
    """
    now = datetime.datetime.now(datetime.timezone.utc).astimezone()

    result = {
        "date": now.strftime("%Y-%m-%d"),
        "time": now.strftime("%H:%M:%S"),
        "timezone": str(now.tzinfo)
    }

    logger.info(f"get_current_time → {result}")
    return result

# -----------------------------------
# Tool 2: Weather
# -----------------------------------
@mcp.tool()
async def get_weather(city: str) -> dict:
    """
    Fetch current weather for a given city.
    Uses Open-Meteo API (no API key required).
    """

    try:
        async with httpx.AsyncClient(timeout=5.0, verify=False) as client:

            # Step 1: Convert city → lat/lon
            geo_url = "https://geocoding-api.open-meteo.com/v1/search"
            geo_resp = await client.get(geo_url, params={
                "name": city,
                "count": 1
            })
            geo_data = geo_resp.json()

            if not geo_data.get("results"):
                return {"error": f"City '{city}' not found"}

            location = geo_data["results"][0]
            lat = location["latitude"]
            lon = location["longitude"]

            # Step 2: Fetch weather
            weather_url = "https://api.open-meteo.com/v1/forecast"
            weather_resp = await client.get(weather_url, params={
                "latitude": lat,
                "longitude": lon,
                "current_weather": True
            })
            weather_data = weather_resp.json()

            current = weather_data.get("current_weather", {})

            result = {
                "city": city,
                "latitude": lat,
                "longitude": lon,
                "temperature_celsius": current.get("temperature"),
                "windspeed_kmh": current.get("windspeed"),
                "weathercode": current.get("weathercode"),
                "timestamp": current.get("time")
            }

            logger.info(f"get_weather({city}) → {result}")
            return result

    except Exception as e:
        logger.error(f"Weather API failed: {str(e)}")
        return {"error": f"Weather service unavailable: {str(e)}"}
    
#
# Health Check
#
@mcp.tool()
def health_check() -> dict:
    """Simple health check endpoint"""
    return {"status": "ok"}


# -----------------------------------
# Run Server
# -----------------------------------
if __name__ == "__main__":
    # You can run via stdio (default MCP style)
    # OR expose via HTTP (better for production)

    # Option 1: stdio (for local agent integration)
    # mcp.run()

    # Option 2: HTTP server (recommended)
    mcp.run(transport="sse")
    