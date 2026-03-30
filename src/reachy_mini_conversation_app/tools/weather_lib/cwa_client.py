"""Client for Taiwan Central Weather Administration (CWA) API."""
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, Optional
import httpx

logger = logging.getLogger(__name__)


class CWAClient:
    """Client for interacting with Taiwan CWA Open Data API."""
    
    BASE_URL = "https://opendata.cwa.gov.tw/api/v1/rest/datastore"
    
    # 主要資料集
    FORECAST_DATASET = "F-C0032-001"  # 一般天氣預報-今明36小時天氣預報
    OBSERVATION_DATASET = "O-A0003-001"  # 自動氣象站-氣象觀測資料
    
    # 台灣縣市列表
    TAIWAN_LOCATIONS = [
        "宜蘭縣", "花蓮縣", "臺東縣", "澎湖縣", "金門縣", "連江縣",
        "臺北市", "新北市", "桃園市", "臺中市", "臺南市", "高雄市",
        "基隆市", "新竹市", "嘉義市",
        "新竹縣", "苗栗縣", "彰化縣", "南投縣", "雲林縣", "嘉義縣", "屏東縣"
    ]
    
    def __init__(self, api_key: str, cache_expire_seconds: int = 1800):
        """Initialize CWA client.
        
        Args:
            api_key: CWA API authorization key
            cache_expire_seconds: Cache expiration time in seconds (default: 30 minutes)
        """
        self.api_key = api_key
        self.cache_expire_seconds = cache_expire_seconds
        self._cache: Dict[str, tuple[datetime, Any]] = {}
        self._http_client = httpx.AsyncClient(timeout=30.0, verify=False)
    
    async def __aenter__(self):
        """Async context manager entry."""
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self._http_client.aclose()
    
    def _get_cache(self, key: str) -> Optional[Any]:
        """Get cached data if not expired."""
        if key in self._cache:
            timestamp, data = self._cache[key]
            if datetime.now() - timestamp < timedelta(seconds=self.cache_expire_seconds):
                logger.info(f"Cache hit: {key}")
                return data
            else:
                del self._cache[key]
        return None
    
    def _set_cache(self, key: str, data: Any) -> None:
        """Set cache data."""
        self._cache[key] = (datetime.now(), data)
        logger.info(f"Cache set: {key}")
    
    async def _make_request(self, dataset: str, params: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        """Make HTTP request to CWA API with retry logic.
        
        Args:
            dataset: Dataset ID
            params: Additional query parameters
            
        Returns:
            API response data
            
        Raises:
            Exception: If request fails after retries
        """
        url = f"{self.BASE_URL}/{dataset}"
        
        query_params = {"Authorization": self.api_key}
        if params:
            query_params.update(params)
        
        max_retries = 3
        for attempt in range(max_retries):
            try:
                logger.info(f"Making request to {dataset} (attempt {attempt + 1}/{max_retries})")
                response = await self._http_client.get(url, params=query_params)
                response.raise_for_status()
                
                data = response.json()
                
                # Check API success status
                if data.get("success") != "true":
                    raise Exception(f"API returned success=false: {data}")
                
                return data
            
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 429:  # Rate limit
                    wait_time = 2 ** attempt  # Exponential backoff
                    logger.warning(f"Rate limited, waiting {wait_time}s before retry")
                    await asyncio.sleep(wait_time)
                    continue
                raise Exception(f"HTTP error {e.response.status_code}: {e.response.text}")
            
            except httpx.RequestError as e:
                if attempt < max_retries - 1:
                    wait_time = 2 ** attempt
                    logger.warning(f"Request error, retrying in {wait_time}s: {e}")
                    await asyncio.sleep(wait_time)
                    continue
                raise Exception(f"Request failed after {max_retries} attempts: {e}")
        
        raise Exception("Request failed after all retries")
    
    def _normalize_location(self, location: str) -> str:
        """Normalize location name for matching.
        
        Handles common variations:
        - 台北 -> 臺北
        - 台中 -> 臺中
        - 台南 -> 臺南
        - 台東 -> 臺東
        """
        # Replace 台 with 臺
        normalized = location.replace("台", "臺")
        
        # Ensure proper suffix (市/縣)
        if normalized in ["臺北", "新北", "桃園", "臺中", "臺南", "高雄", "基隆", "新竹", "嘉義"]:
            if not normalized.endswith(("市", "縣")):
                # Try with 市 first
                if f"{normalized}市" in self.TAIWAN_LOCATIONS:
                    normalized = f"{normalized}市"
                elif f"{normalized}縣" in self.TAIWAN_LOCATIONS:
                    normalized = f"{normalized}縣"
        
        return normalized
    
    async def get_forecast(self, location: str) -> Dict[str, Any]:
        """Get weather forecast for a location.
        
        Args:
            location: City/county name (e.g., 臺北市, 高雄市)
            
        Returns:
            Weather forecast data
        """
        # Normalize location
        location = self._normalize_location(location)
        
        # Check cache
        cache_key = f"forecast_{location}"
        cached = self._get_cache(cache_key)
        if cached:
            return cached
        
        # Validate location
        if location not in self.TAIWAN_LOCATIONS:
            return {
                "error": f"未知的地區：{location}",
                "available_locations": self.TAIWAN_LOCATIONS
            }
        
        try:
            data = await self._make_request(
                self.FORECAST_DATASET,
                {"locationName": location}
            )
            
            # Extract relevant forecast data
            records = data.get("records", {})
            locations = records.get("location", [])
            
            if not locations:
                return {"error": f"找不到 {location} 的天氣資料"}
            
            location_data = locations[0]
            weather_elements = location_data.get("weatherElement", [])
            
            # Parse weather elements into readable format
            forecast = {
                "location": location_data.get("locationName"),
                "update_time": records.get("datasetDescription"),
                "forecast_periods": []
            }
            
            # Get time periods from first element
            if weather_elements:
                time_periods = weather_elements[0].get("time", [])
                
                for time_period in time_periods:
                    period_data = {
                        "start_time": time_period.get("startTime"),
                        "end_time": time_period.get("endTime"),
                    }
                    
                    # Extract all weather parameters for this time period
                    for element in weather_elements:
                        element_name = element.get("elementName")
                        # Find matching time period in this element
                        for t in element.get("time", []):
                            if t.get("startTime") == time_period.get("startTime"):
                                parameter = t.get("parameter", {})
                                period_data[element_name] = parameter.get("parameterName")
                                break
                    
                    forecast["forecast_periods"].append(period_data)
            
            # Cache result
            self._set_cache(cache_key, forecast)
            
            return forecast
        
        except Exception as e:
            logger.error(f"Error getting forecast for {location}: {e}")
            return {"error": str(e)}
    
    async def get_current_weather(self, location: str) -> Dict[str, Any]:
        """Get current weather observation for a location.
        
        Note: This returns observation station data, which may not match city names exactly.
        For city-level forecasts, use get_forecast() instead.
        
        Args:
            location: City/county name
            
        Returns:
            Current weather observation data
        """
        location = self._normalize_location(location)
        
        # For current weather, we'll return the latest forecast period
        # as CWA observation API uses station names, not city names
        forecast = await self.get_forecast(location)
        
        if "error" in forecast:
            return forecast
        
        # Return the first (most recent) forecast period as "current" weather
        if forecast.get("forecast_periods"):
            current = forecast["forecast_periods"][0].copy()
            current["location"] = forecast["location"]
            current["note"] = "基於最新天氣預報資料"
            return current
        
        return {"error": "無法取得即時天氣資料"}
    
    async def list_locations(self) -> Dict[str, Any]:
        """List all available locations.
        
        Returns:
            Dictionary with list of available locations
        """
        return {
            "locations": self.TAIWAN_LOCATIONS,
            "count": len(self.TAIWAN_LOCATIONS),
            "note": "查詢時請使用完整名稱，例如：臺北市、高雄市、花蓮縣"
        }
