# 天氣功能設置指南

## 概述
Reachy Mini 現已支援查詢台灣天氣資訊功能，使用中央氣象局 (CWA) Open Data API。

## 安裝步驟

### 1. 申請 CWA API Key

1. 前往中央氣象局開放資料平台：https://opendata.cwa.gov.tw/
2. 註冊帳號（如果還沒有）
3. 登入後，前往「會員專區」-> 「API 授權碼」
4. 申請一個新的 API 授權碼（免費）

### 2. 配置環境變數

編輯 `reachy_mini_conversation_app/.env` 檔案：

```bash
cd /home/pollen/reachy_mini_conversation_app
nano .env
```

新增或更新以下設定：

```
CWA_API_KEY=你的API授權碼
```

### 3. 驗證安裝

確認 weather-mcp-server 已安裝：

```bash
ls -la /home/pollen/weather-mcp-server
```

應該看到：
- src/weather_mcp/ 目錄
- .venv/ 虛擬環境
- pyproject.toml 等檔案

### 4. 測試天氣功能

啟動 Reachy Mini 對話應用後，可以詢問：

- 「台北今天天氣如何？」
- 「高雄的天氣預報」
- 「台中未來天氣」

## 使用範例

### 查詢即時天氣
> 使用者：「台北現在天氣如何？」

Reachy Mini 會自動調用 weather tool 查詢台北市的即時天氣資訊。

### 查詢天氣預報
> 使用者：「高雄未來兩天的天氣預報」

Reachy Mini 會查詢高雄市的未來 36 小時天氣預報。

### 支援的地區

所有台灣縣市都支援：
- 直轄市：臺北市、新北市、桃園市、臺中市、臺南市、高雄市
- 省轄市：基隆市、新竹市、嘉義市
- 縣：新竹縣、苗栗縣、彰化縣、南投縣、雲林縣、嘉義縣、屏東縣、宜蘭縣、花蓮縣、臺東縣、澎湖縣、金門縣、連江縣

**提示：** 可以使用簡稱（如「台北」）或完整名稱（如「臺北市」），系統會自動識別。

## 技術細節

### Weather Tool 參數

- `location` (必填): 城市或縣市名稱
- `query_type` (選填): 
  - `current`: 即時天氣資訊（預設）
  - `forecast`: 未來 36 小時天氣預報

### 快取機制

天氣資料會自動快取 30 分鐘，減少 API 請求次數。

### API 限制

中央氣象局 API 有每日請求次數限制：
- 免費會員：每日限 3000 次

建議避免頻繁查詢同一地區的天氣。

## 故障排除

### 錯誤：「CWA_API_KEY 未設定」

**原因：** 環境變數未正確設定

**解決方法：**
1. 檢查 `.env` 檔案是否包含 `CWA_API_KEY=...`
2. 確認 API Key 沒有空格或其他多餘字元
3. 重啟 Reachy Mini 對話應用

### 錯誤：「Weather MCP 服務器未正確安裝」

**原因：** weather-mcp-server 模組找不到

**解決方法：**
```bash
cd /home/pollen/weather-mcp-server
source .venv/bin/activate
pip install -e .
```

### 錯誤：「未知的地區」

**原因：** 地區名稱不正確

**解決方法：**
- 使用完整的縣市名稱（如「臺北市」而非「台北」）
- 注意「台」和「臺」的差異（系統會自動轉換）
- 使用「市」或「縣」後綴

### 天氣資料不準確

**原因：** 可能是快取資料

**解決方法：**
- 等待 30 分鐘快取過期
- 或重啟應用清除快取

## 更新日誌

- 2026-02-20: 初始版本，支援基本天氣查詢和預報功能

## 支援

如有問題，請檢查：
1. CWA API Key 是否有效
2. 網路連線是否正常
3. weather-mcp-server 是否正確安裝

相關連結：
- 中央氣象局開放資料平台：https://opendata.cwa.gov.tw/
- Weather MCP Server：/home/pollen/weather-mcp-server/
- Reachy Mini 文件：https://docs.pollen-robotics.com/
