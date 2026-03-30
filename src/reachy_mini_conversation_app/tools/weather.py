"""Weather tool for querying Taiwan weather data."""
import os
import logging
from typing import Any, Dict

from reachy_mini_conversation_app.tools.core_tools import Tool, ToolDependencies


logger = logging.getLogger(__name__)


class Weather(Tool):
    """Query Taiwan weather information via CWA API."""

    name = "weather"
    description = "查詢台灣地區的天氣資訊或天氣預報"
    parameters_schema = {
        "type": "object",
        "properties": {
            "location": {
                "type": "string",
                "description": "城市或縣市名稱，例如：台北市、高雄市、台中市（也可以使用簡稱如：台北、高雄）",
            },
            "query_type": {
                "type": "string",
                "enum": ["current", "forecast"],
                "description": "查詢類型：current=即時天氣資訊，forecast=未來36小時天氣預報（預設為current）",
            },
        },
        "required": ["location"],
    }
    
    _cwa_client_class = None  # Lazy-loaded CWA client class

    @classmethod
    def _load_cwa_client(cls):
        """Lazy load CWA client."""
        if cls._cwa_client_class is not None:
            return cls._cwa_client_class
        
        # Import from internal weather_lib
        from reachy_mini_conversation_app.tools.weather_lib.cwa_client import CWAClient
        cls._cwa_client_class = CWAClient
        logger.info("Loaded CWAClient from internal weather_lib")
        return cls._cwa_client_class

    async def __call__(self, deps: ToolDependencies, **kwargs: Any) -> Dict[str, Any]:
        """Query weather information.
        
        Args:
            deps: Tool dependencies (not used for weather)
            location: Location to query (city/county name)
            query_type: Type of query (current or forecast), defaults to current
            
        Returns:
            Weather data or error message
        """
        location = (kwargs.get("location") or "").strip()
        query_type = (kwargs.get("query_type") or "current").strip()
        
        if not location:
            logger.warning("weather: empty location")
            return {"error": "請提供查詢地區名稱"}
        
        logger.info(f"Tool call: weather location={location} type={query_type}")
        
        try:
            # Get API key from environment
            api_key = os.getenv("CWA_API_KEY")
            if not api_key:
                logger.error("CWA_API_KEY not set in environment")
                return {
                    "error": "CWA_API_KEY 未設定。請在 .env 檔案中設定中央氣象局 API Key。",
                    "help": "請前往 https://opendata.cwa.gov.tw/user/authkey 申請 API 授權碼"
                }
            
            # Load CWA client class (lazy loading)
            CWAClient = self._load_cwa_client()
            
            # Create client and query
            async with CWAClient(api_key) as client:
                if query_type == "forecast":
                    result = await client.get_forecast(location)
                else:
                    result = await client.get_current_weather(location)
                
                # Format the result for better readability
                if "error" not in result:
                    logger.info(f"Weather query successful for {location}")
                else:
                    logger.warning(f"Weather query returned error: {result['error']}")
                
                return result
        
        except ImportError as e:
            logger.error(f"Failed to import CWAClient: {e}")
            return {
                "error": "Weather 模組未正確安裝",
                "detail": str(e),
                "help": "請檢查應用是否正確安裝"
            }
        
        except Exception as e:
            logger.error(f"Weather query failed: {e}", exc_info=True)
            return {"error": f"查詢天氣時發生錯誤: {str(e)}"}
