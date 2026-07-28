---
name: gaode-maps
description: >-
  Gaode (Amap) Maps integration via MCP. Capabilities: geocoding, reverse
  geocoding, POI search, weather, IP location, district lookup. Use when:
  location queries, address-to-coordinate conversion, local search, weather
  checks, administrative boundary lookups.
allowed-tools: mcp__gaode__geocode, mcp__gaode__regeocode, mcp__gaode__search_poi, mcp__gaode__weather, mcp__gaode__ip_location, mcp__gaode__district
metadata:
  provider: Gaode (Amap) Open Platform
  api: REST API v3
  coordinate_system: GCJ-02 (Chinese national standard)
  requires: API key configured in config.json → mcp_servers.gaode.key
---

# Gaode (Amap) Maps Skill

Integrates 6 Gaode Web Service APIs as MCP tools through mini-cc.

## Prerequisites

Before using this skill, ensure the Gaode API key is set in `config.json`:

```json
{
  "mcp_servers": {
    "gaode": {
      "key": "your-amap-api-key",
      "base_url": "https://restapi.amap.com/v3"
    }
  }
}
```

Connect to the server inside mini-cc:

```
connect_mcp gaode
```

This registers all 6 tools with the prefix `mcp__gaode__`.

## Available Tools

### 1. Geocoding — Address → Coordinates

Converts a structured or free-form address into longitude/latitude coordinates.

**Tool:** `mcp__gaode__geocode(address: str)`  
**API:** `/v3/geocode/geo`  
**Example:**

```
mcp__gaode__geocode(address="北京市海淀区中关村")
→ {"status":"1","geocodes":[{"location":"116.310,39.983",...}]}
```

**Use when:**
- User asks "Where is {place}?"
- Need coordinates for a named location
- Building location-aware features

---

### 2. Reverse Geocoding — Coordinates → Address

Converts longitude/latitude back to a human-readable address.

**Tool:** `mcp__gaode__regeocode(location: str)`  
**API:** `/v3/geocode/regeo`  
**Example:**

```
mcp__gaode__regeocode(location="116.38,39.90")
→ {"status":"1","regeocode":{"formatted_address":"北京市海淀区..."}}
```

**Use when:**
- User asks "What's at this location?"
- Converting GPS coordinates to readable names
- Building check-in or location-sharing features

---

### 3. POI Search — Find Places by Keywords

Searches for Points of Interest (restaurants, hotels, shops, etc.) by keyword.

**Tool:** `mcp__gaode__search_poi(keywords: str, city?: str)`  
**API:** `/v3/place/text`  
**Example:**

```
mcp__gaode__search_poi(keywords="咖啡", city="上海")
→ {"status":"1","pois":[{"name":"星巴克","address":"...","location":"..."}]}
```

**Use when:**
- User asks "Find {category} near {place}"
- Looking for specific businesses or services
- Building location-based recommendation features

---

### 4. Weather — Real-time Weather

Gets current weather conditions for a city by its administrative code (adcode).

**Tool:** `mcp__gaode__weather(city: str)`  
**API:** `/v3/weather/weatherInfo`  
**Example:**

```
mcp__gaode__weather(city="110000")
→ {"status":"1","lives":[{"city":"北京市","weather":"晴","temperature":"25"}]}
```

**Use when:**
- User asks "What's the weather in {city}?"
- Building weather-aware applications
- Trip planning or outdoor activity suggestions

**Common adcodes:** Beijing `110000`, Shanghai `310000`, Guangzhou `440100`, Shenzhen `440300`, Hangzhou `330100`

---

### 5. IP Location — Locate by IP

Estimates geographic location from an IP address.

**Tool:** `mcp__gaode__ip_location(ip?: str)`  
**API:** `/v3/ip`  
**Example:**

```
mcp__gaode__ip_location(ip="8.8.8.8")
→ {"status":"1","province":"北京市","city":"北京市","rectangle":"..."}

mcp__gaode__ip_location()
→ (returns location of current machine's IP)
```

**Use when:**
- User asks "Where am I?"
- Server-side IP geolocation
- Analytics or access logging features

---

### 6. District — Administrative Boundaries

Queries China's administrative divisions at province/city/district levels.

**Tool:** `mcp__gaode__district(keywords: str, subdistrict?: int)`  
**API:** `/v3/config/district`  
**Example:**

```
mcp__gaode__district(keywords="海淀区", subdistrict=1)
→ {"status":"1","districts":[{"name":"海淀区","level":"district","polyline":"..."}]}
```

**Use when:**
- User asks "What districts are in {city}?"
- Need administrative boundary data
- Building region-selector components

---

## Common Workflows

### Workflow 1: "Weather at a named place"

```
1. mcp__gaode__geocode(address="杭州市西湖区")
   → location: "120.148,30.281"
2. Use the adcode from geocode response or query district
3. mcp__gaode__weather(city="330106")
   → weather info for Xihu District
```

### Workflow 2: "Find coffee shops near me"

```
1. mcp__gaode__ip_location()
   → get current city
2. mcp__gaode__search_poi(keywords="咖啡", city="杭州市")
   → list of nearby coffee shops
```

### Workflow 3: "Build a city selector with coordinates"

```
1. mcp__gaode__district(keywords="中国", subdistrict=1)
   → all provinces
2. For each city, mcp__gaode__geocode(address=city_name)
   → populate coordinate database
```

## Coordinate System Note

Gaode uses **GCJ-02** (Chinese national standard), which differs from WGS-84 (GPS) by ~100-700 meters. For GPS compatibility, apply GCJ-02 → WGS-84 conversion before plotting on international maps (OpenStreetMap, Google Maps outside China).

## Error Codes

| infocode | Meaning |
|----------|---------|
| 10000 | Success |
| 10001 | Invalid key |
| 10003 | Daily quota exceeded |
| 10009 | Request parameters error |
| 20000 | Unknown server error |
| 30003 | No results found |
