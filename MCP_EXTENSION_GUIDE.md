# MCP 功能擴充指南

本指南說明如何為 Reachy Mini 對話應用擴充新的 MCP 功能。

## 修改位置總覽

擴充新的 MCP 功能需要修改以下位置：

```
1. 建立功能模組（獨立目錄）
   └── /home/pollen/my-feature-module/

2. Reachy Mini 應用
   ├── tools/my_feature.py                    # 新增 Tool
   ├── profiles/<profile>/tools.txt           # 註冊 Tool
   ├── .env                                   # API Key
   └── .env.example                           # API Key 範本
```

---

## 完整步驟（以新增天氣功能為例）

### 步驟 1：建立功能模組目錄

```bash
mkdir -p /home/pollen/my-feature-module/src/my_feature
cd /home/pollen/my-feature-module
```

### 步驟 2：建立 API 客戶端

創建 `src/my_feature/client.py`:

```python
import httpx
import logging
from typing import Dict, Any

class MyFeatureClient:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self._http_client = httpx.AsyncClient(timeout=30.0, verify=False)
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self._http_client.aclose()
    
    async def query(self, param: str) -> Dict[str, Any]:
        try:
            response = await self._http_client.get(
                "https://api.example.com/endpoint",
                params={"key": self.api_key, "q": param}
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            return {"error": str(e)}
```

### 步驟 3：建立 Tool（在 Reachy Mini 應用中）

創建 `tools/my_feature.py`:

```python
import os
import sys
import logging
from typing import Any, Dict
from reachy_mini_conversation_app.tools.core_tools import Tool, ToolDependencies

class MyFeature(Tool):
    name = "my_feature"
    description = "查詢我的功能資料"
    parameters_schema = {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "查詢參數"}
        },
        "required": ["query"]
    }
    
    _client_class = None
    
    @classmethod
    def _load_client(cls):
        if cls._client_class:
            return cls._client_class
        
        module_path = "/home/pollen/my-feature-module/src"
        if os.path.exists(module_path) and module_path not in sys.path:
            sys.path.insert(0, module_path)
        
        from my_feature.client import MyFeatureClient
        cls._client_class = MyFeatureClient
        return cls._client_class
    
    async def __call__(self, deps: ToolDependencies, **kwargs: Any) -> Dict[str, Any]:
        query = kwargs.get("query", "").strip()
        if not query:
            return {"error": "請提供查詢參數"}
        
        api_key = os.getenv("MY_FEATURE_API_KEY")
        if not api_key:
            return {"error": "MY_FEATURE_API_KEY 未設定"}
        
        try:
            ClientClass = self._load_client()
            async with ClientClass(api_key) as client:
                return await client.query(query)
        except Exception as e:
            return {"error": str(e)}
```

### 步驟 4：註冊到 Profile

編輯 `profiles/example/tools.txt`，新增一行：

```
my_feature
```

### 步驟 5：配置環境變數

編輯 `.env`，新增：

```
MY_FEATURE_API_KEY=your_actual_api_key
```

編輯 `.env.example`，新增：

```
MY_FEATURE_API_KEY=
```

### 步驟 6：重啟應用

```bash
# 停止現有應用後重新啟動
cd /home/pollen/reachy_mini_conversation_app
source .venv/bin/activate
reachy-mini-conversation-app --head-tracker mediapipe
```

---

## 修改位置快速參考

| 檔案/目錄 | 作用 | 範例 |
|----------|------|------|
| `/home/pollen/<module>/src/<module>/client.py` | API 客戶端 | `weather-mcp-server/src/weather_mcp/cwa_client.py` |
| `tools/<name>.py` | Tool 類別 | `tools/weather.py` |
| `profiles/<profile>/tools.txt` | 啟用 Tool | 加入 `weather` |
| `.env` | API Key（實際） | `CWA_API_KEY=CWA-...` |
| `.env.example` | API Key（範本） | `CWA_API_KEY=` |

---

## 實際範例：天氣功能

### 已修改的檔案

1. **功能模組**:
   - `/home/pollen/weather-mcp-server/src/weather_mcp/cwa_client.py`

2. **Tool**:
   - `src/reachy_mini_conversation_app/tools/weather.py`

3. **Profile 註冊**:
   - `src/reachy_mini_conversation_app/profiles/example/tools.txt`（加入 `weather`）
   - `src/reachy_mini_conversation_app/profiles/default/tools.txt`（加入 `weather`）

4. **環境變數**:
   - `.env`（加入 `CWA_API_KEY=CWA-C68C8639-D344-465F-AE5A-FE32D33D8D7B`）
   - `.env.example`（加入 `CWA_API_KEY=`）

5. **文件**:
   - `WEATHER_SETUP.md`

---

## 關鍵要點

### ✅ 必須修改的位置

1. **建立功能模組**（獨立目錄）
   - API 客戶端實作
   - 錯誤處理、快取等邏輯

2. **建立 Tool**（`tools/` 目錄）
   - 繼承 `Tool` 基類
   - 定義 `name`, `description`, `parameters_schema`
   - 實作 `__call__` 方法

3. **註冊 Tool**（`profiles/<profile>/tools.txt`）
   - 在 tools.txt 中新增一行工具名稱

4. **設定環境變數**（`.env` 和 `.env.example`）
   - API Key 或其他配置

5. **重啟應用**
   - 讓新的 Tool 被載入

### 🎯 Tool 開發模式

```
功能模組（API Client）
    ↓
Tool 類別（整合層）
    ↓
Profile 註冊（啟用）
    ↓
環境變數（配置）
```

---

## 測試新功能

```python
cd /home/pollen/reachy_mini_conversation_app
source .venv/bin/activate

python << PYEOF
import os
import asyncio
os.environ[MY_FEATURE_API_KEY] = test_key

from reachy_mini_conversation_app.tools.my_feature import MyFeature

async def test():
    tool = MyFeature()
    result = await tool(deps=None, query="test")
    print("Result:", result)

asyncio.run(test())
PYEOF
```

---

## 常見問題

### Q: 為什麼要分離功能模組和 Tool？

**A:** 
- **功能模組**：專注 API 呼叫，可獨立測試
- **Tool**：專注整合，處理參數轉換

### Q: 一定要建立獨立模組嗎？

**A:** 簡單功能可直接在 Tool 中實作。使用外部 API 時建議分離。

### Q: 如何除錯？

**A:** 
1. 檢查 tool 是否載入：啟動時看 log
2. 測試 API 客戶端：獨立運行測試腳本
3. 使用 `--debug` 模式啟動應用

---

## 參考資源

- [天氣功能設置指南](WEATHER_SETUP.md)
- [Copilot 指南](.github/copilot-instructions.md)
- [貢獻指南](CONTRIBUTING.md)
