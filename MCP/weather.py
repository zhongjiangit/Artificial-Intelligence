import logging
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP

# Use built-in logging
logger = logging.getLogger("weather")
logger.setLevel(logging.INFO)
# Prevent duplicated handlers internally if any
logger.handlers.clear()

mcp = FastMCP("weather", log_level="ERROR")

# constants
NWS_API_BASE = "https://api.weather.gov"
USER_AGENT = "weather-app/1.0"


async def make_nws_request(url: str) -> dict[str, Any] | None:
    """Make a request to the NWS API with proper error handling."""
    logger.info(f"Making NWS API request to: {url}")
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/geo+json, application/json",
    }
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, headers=headers, timeout=30.0)
            response.raise_for_status()
            logger.info(f"Successfully received response from {url}")
            return response.json()
        except Exception as e:
            logger.error(f"Failed to fetch data from {url}: {e}")
            return None


def format_alert(feature: dict) -> str:
    """Format an alert feature into a readable string."""
    props = feature["properties"]
    return f"""
            Event: {props.get("event", "Unknown")}
            Area: {props.get("areaDesc", "Unknown")}
            Severity: {props.get("severity", "Unknown")}
            Description: {props.get("description", "No description available.")}
            Instruction: {props.get("instruction", "No specific instructions provided.")}
            """


@mcp.tool()
async def get_alerts(state: str) -> str:
    """Get current weather alerts for a given state.
    Args:
        state: The two-letter state code (e.g., "CA" for California).
    """
    logger.info(f"get_alerts called for state: {state}")
    url = f"{NWS_API_BASE}/alerts/active?area={state.upper()}"
    data = await make_nws_request(url)
    if not data or "features" not in data:
        return "Unable to retrieve alerts at this time."
    if not data["features"]:
        return f"No active alerts for {state.upper()}."
    alerts = [format_alert(feature) for feature in data["features"]]
    return "\n\n".join(alerts)


@mcp.tool()
async def get_forecast(lat: float, lon: float) -> str:
    """Get the current weather forecast for a given latitude and longitude.
    Args:
        lat: Latitude of the location.
        lon: Longitude of the location.
    """
    logger.info(f"get_forecast called with lat={lat}, lon={lon}")
    url = f"{NWS_API_BASE}/points/{lat},{lon}"
    data = await make_nws_request(url)

    if not data or "properties" not in data or "forecast" not in data["properties"]:
        return "Unable to retrieve forecast at this time."

    forecast_url = data["properties"]["forecast"]
    forecast_data = await make_nws_request(forecast_url)

    if (
        not forecast_data
        or "properties" not in forecast_data
        or "periods" not in forecast_data["properties"]
    ):
        return "Unable to retrieve forecast details at this time."

    periods = forecast_data["properties"]["periods"]
    forecasts = []
    for period in periods[:5]:  # only show next 5 periods
        forecast = f""" 
        {period["name"]}:
        Temperature: {period["temperature"]}°{period["temperatureUnit"]}
        Wind: {period["windSpeed"]} {period["windDirection"]}
        Forecast: {period["detailedForecast"]}
        """
        forecasts.append(forecast)
    return "\n\n".join(forecasts)


if __name__ == "__main__":
    # Initialize and run the MCP server
    mcp.run(transport="stdio")
    mcp.run(transport="stdio")
