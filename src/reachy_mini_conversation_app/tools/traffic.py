import logging
import json
from typing import Any, Dict
from reachy_mini_conversation_app.tools.core_tools import Tool, ToolDependencies
logger = logging.getLogger(__name__)
MCP_URL = "http://192.168.68.110:8012/mcp"
class Traffic(Tool):
    name = "traffic"
    description = "Query Taiwan real-time highway and road traffic conditions via TDX MCP server"
    parameters_schema = {
        "type": "object",
        "properties": {
            "query_type": {"type": "string", "enum": ["freeway","travel_time","incident","road","news"],
                "description": "freeway=highway live, travel_time=travel time, incident=incidents, road=city roads, news=highway news"},
            "route_name": {"type": "string", "description": "Highway name e.g. guodao-1 or guodao-3"},
            "county": {"type": "string", "description": "City name for road query e.g. Taipei"},
            "area": {"type": "string", "description": "Area keyword for incident query"}
        },
        "required": ["query_type"]
    }
    async def _call_mcp(self, tool_name: str, arguments: dict) -> Any:
        from mcp.client.streamable_http import streamablehttp_client
        from mcp import ClientSession
        async with streamablehttp_client(MCP_URL) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool(tool_name, arguments)
                if result.content and len(result.content) > 0:
                    text = result.content[0].text
                    try:
                        return json.loads(text)
                    except Exception:
                        return {"result": text}
                return {"result": "No data returned"}
    async def __call__(self, deps: ToolDependencies, **kwargs: Any) -> Dict[str, Any]:
        qt = (kwargs.get("query_type") or "freeway").strip()
        route = (kwargs.get("route_name") or "").strip()
        county = (kwargs.get("county") or "").strip()
        area = (kwargs.get("area") or "").strip()
        logger.info("Traffic MCP call: type=%s route=%s county=%s", qt, route, county)
        try:
            if qt == "freeway":
                args = {"top": 500}
                if route: args["filter_expr"] = "RoadName eq " + chr(39) + route + chr(39)
                return await self._call_mcp("get_freeway_live", args)
            elif qt == "travel_time":
                args = {"top": 200}
                if route: args["filter_expr"] = "RoadName eq " + chr(39) + route + chr(39)
                return await self._call_mcp("get_freeway_travel_time", args)
            elif qt == "incident":
                args = {}
                if area: args["filter_expr"] = "contains(RoadSectionLocation/StartAddress, " + chr(39) + area + chr(39) + ")"
                return await self._call_mcp("get_traffic_incidents", args)
            elif qt == "road":
                return await self._call_mcp("get_road_live", {"county": county or "Taipei"})
            elif qt == "news":
                return await self._call_mcp("get_freeway_news", {})
            return {"error": "Unknown query_type: " + qt}
        except Exception as e:
            logger.error("Traffic MCP call failed: %s", e, exc_info=True)
            return {"error": "Traffic query failed: " + str(e)}
