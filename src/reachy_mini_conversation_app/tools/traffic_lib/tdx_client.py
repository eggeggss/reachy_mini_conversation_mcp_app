import os
import time
import httpx
import logging
from typing import Dict, List, Optional, Any

logger = logging.getLogger(__name__)

TDX_AUTH_URL = "https://tdx.transportdata.tw/auth/realms/TDXConnect/protocol/openid-connect/token"
TDX_BASE_URL = "https://tdx.transportdata.tw/api/basic"

class TdxClient:
    def __init__(self):
        self._token_cache = {"access_token": None, "expires_at": 0}
        self.client_id = os.getenv("TDX_CLIENT_ID", "")
        self.client_secret = os.getenv("TDX_CLIENT_SECRET", "")

    async def get_token(self) -> str:
        now = time.time()
        if self._token_cache["access_token"] and now < self._token_cache["expires_at"] - 30:
            return self._token_cache["access_token"]
        if not self.client_id:
            raise ValueError("TDX_CLIENT_ID not set")
        async with httpx.AsyncClient(verify=False) as client:
            try:
                resp = await client.post(TDX_AUTH_URL,
                    data={"grant_type": "client_credentials",
                          "client_id": self.client_id,
                          "client_secret": self.client_secret},
                    timeout=10.0)
                resp.raise_for_status()
                data = resp.json()
                self._token_cache["access_token"] = data["access_token"]
                self._token_cache["expires_at"] = now + data.get("expires_in", 3600)
                return self._token_cache["access_token"]
            except Exception as e:
                logger.error("TDX Auth failed: %s", e)
                raise

    async def _get(self, path: str, params: Optional[Dict] = None) -> Any:
        try:
            token = await self.get_token()
            headers = {"Authorization": "Bearer " + token, "Accept": "application/json"}
            url = TDX_BASE_URL + path
            async with httpx.AsyncClient(timeout=30.0, verify=False) as client:
                resp = await client.get(url, headers=headers, params=params or {})
                if resp.status_code == 404:
                    return {"error": "Resource not found (404)"}
                resp.raise_for_status()
                return resp.json()
        except Exception as e:
            logger.error("TDX API failed %s: %s", path, e)
            return {"error": str(e)}

    def _level_text(self, level: int) -> str:
        mapping = {0: "🟢 順暢", 1: "🟡 緩慢", 2: "🔴 壅塞", 3: "⚫ 無資料"}
        return mapping.get(level, "未知(" + str(level) + ")")

    async def get_freeway_live(self, route_name: str = "", direction: int = -1, top: int = 500) -> Dict:
        params = {"$format": "JSON", "$top": top}
        data = await self._get("/v2/Road/Traffic/Live/Freeway", params)
        if "error" in data:
            return data
        result = []
        items = data if isinstance(data, list) else data.get("LiveTraffics", [])
        for item in items:
            if route_name and route_name not in (item.get("RoadName") or ""):
                continue
            if direction != -1 and item.get("Direction") != direction:
                continue
            result.append({
                "section_id": item.get("SectionID"),
                "speed": item.get("TravelSpeed"),
                "level": item.get("CongestionLevel"),
                "level_text": self._level_text(item.get("CongestionLevel", 3))
            })
        return {"count": len(result), "data": result[:50]}

    async def get_travel_time(self, route_name: str = "國道1號", direction: int = -1) -> Dict:
        # TravelTime/Freeway returns 404 for basic accounts; use Live/Freeway which has TravelTime field
        params = {"$format": "JSON", "$top": 500}
        data = await self._get("/v2/Road/Traffic/Live/Freeway", params)
        if "error" in data:
            return data
        result = []
        items = data if isinstance(data, list) else data.get("LiveTraffics", [])
        for item in items:
            if route_name and route_name not in (item.get("RoadName") or ""):
                continue
            if direction != -1 and item.get("Direction") != direction:
                continue
            sec = item.get("TravelTime") or 0
            result.append({
                "section_id": item.get("SectionID"),
                "speed": item.get("TravelSpeed"),
                "minutes": round(sec / 60, 1) if sec else None,
                "level": item.get("CongestionLevel"),
                "level_text": self._level_text(item.get("CongestionLevel", 3))
            })
        return {"count": len(result), "data": result}

    async def get_incidents(self, area: str = "", incident_type: str = "") -> Dict:
        params = {"$format": "JSON", "$top": 100}
        data = await self._get("/v2/Road/Traffic/Live/News/Freeway", params)
        if "error" in data:
            return data
        result = []
        items = data if isinstance(data, list) else data.get("News", [])
        for item in items:
            loc = item.get("Location") or item.get("RoadName") or "?"
            if area and area not in loc:
                continue
            result.append({
                "type": item.get("NewsType") or item.get("Title") or "消息",
                "location": loc,
                "desc": item.get("Description") or item.get("Content") or "",
                "impact": item.get("Impact") or ""
            })
        return {"count": len(result), "data": result}

    async def get_road_live(self, county: str) -> Dict:
        city_map = {
            "臺北市": "Taipei", "台北": "Taipei",
            "新北市": "NewTaipei", "新北": "NewTaipei",
            "桃園市": "Taoyuan", "桃園": "Taoyuan",
            "臺中市": "Taichung", "台中": "Taichung",
            "臺南市": "Tainan", "台南": "Tainan",
            "高雄市": "Kaohsiung", "高雄": "Kaohsiung",
            "新竹市": "Hsinchu", "新竹": "Hsinchu",
            "新竹縣": "HsinchuCounty", "宜蘭縣": "Yilan"
        }
        code = city_map.get(county)
        if not code:
            for k, v in city_map.items():
                if county in k:
                    code = v
                    break
        if not code:
            return {"error": "Unsupported city: " + county}
        params = {"$format": "JSON", "$top": 100}
        data = await self._get("/v2/Road/Traffic/Live/City/" + code, params)
        if "error" in data:
            return data
        result = []
        items = data if isinstance(data, list) else data.get("TrafficLives", [])
        for item in items:
            if item.get("LiveStatus", 0) >= 2:
                result.append({
                    "road": item.get("RoadName"),
                    "section": item.get("SectionName"),
                    "status": self._level_text(item.get("LiveStatus", 3)),
                    "speed": item.get("TravelSpeed")
                })
        return {"county": county, "congested_roads_count": len(result), "data": result}
