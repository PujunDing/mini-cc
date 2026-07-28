"""Flask Web 服务 — 附近生活助手 Web 页面."""

from __future__ import annotations

import json
import os
from typing import Any

from flask import Flask, render_template_string, request, jsonify

from .api import (
    load_api_key,
    geocode,
    search_poi,
    get_weather,
    direction,
    run_nearby,
    run_route,
)
from .models import Location, POI


# ── HTML 模板 ───────────────────────────────────────────────────────────

INDEX_HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>🗺 附近生活助手</title>
<style>
  :root { --bg: #f0f2f5; --card-bg: #fff; --primary: #1890ff; --text: #333; --muted: #888; }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: var(--bg); color: var(--text); }
  .header { background: linear-gradient(135deg, #1890ff, #096dd9); color: #fff; padding: 24px; text-align: center; }
  .header h1 { font-size: 24px; }
  .header p { opacity: .85; margin-top: 4px; font-size: 14px; }
  .container { max-width: 960px; margin: 0 auto; padding: 20px; }
  .card { background: var(--card-bg); border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,.08); padding: 20px; margin-bottom: 20px; }
  .card h2 { font-size: 16px; margin-bottom: 12px; border-left: 3px solid var(--primary); padding-left: 8px; }
  .form-row { display: flex; flex-wrap: wrap; gap: 12px; align-items: flex-end; }
  .form-group { display: flex; flex-direction: column; min-width: 160px; }
  .form-group label { font-size: 13px; color: var(--muted); margin-bottom: 4px; }
  .form-group input, .form-group select { padding: 8px 12px; border: 1px solid #d9d9d9; border-radius: 6px; font-size: 14px; outline: none; transition: border-color .2s; }
  .form-group input:focus, .form-group select:focus { border-color: var(--primary); }
  .btn { padding: 8px 24px; border: none; border-radius: 6px; font-size: 14px; cursor: pointer; transition: all .2s; }
  .btn-primary { background: var(--primary); color: #fff; }
  .btn-primary:hover { background: #40a9ff; }
  .btn-primary:disabled { background: #91d5ff; cursor: not-allowed; }
  .btn-outline { background: #fff; color: var(--primary); border: 1px solid var(--primary); margin-left: 8px; }
  .result-section { display: none; }
  .result-section.active { display: block; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th, td { padding: 10px 12px; text-align: left; border-bottom: 1px solid #f0f0f0; }
  th { background: #fafafa; font-weight: 600; }
  tr:hover td { background: #f5f5f5; }
  #map { height: 400px; border-radius: 8px; margin-top: 12px; }
  .info-bar { display: flex; gap: 16px; flex-wrap: wrap; font-size: 13px; color: var(--muted); margin-bottom: 12px; }
  .info-bar span { background: #f5f5f5; padding: 4px 10px; border-radius: 4px; }
  .tabs { display: flex; gap: 4px; margin-bottom: 16px; }
  .tab { padding: 8px 20px; border: 1px solid #d9d9d9; border-radius: 6px 6px 0 0; background: #fafafa; cursor: pointer; font-size: 14px; }
  .tab.active { background: #fff; border-bottom-color: #fff; color: var(--primary); font-weight: 600; }
  .spinner { display: inline-block; width: 14px; height: 14px; border: 2px solid #fff; border-top: 2px solid transparent; border-radius: 50%; animation: spin .6s linear infinite; margin-right: 6px; vertical-align: middle; }
  @keyframes spin { to { transform: rotate(360deg); } }
</style>
</head>
<body>
<div class="header">
  <h1>🗺 附近生活助手</h1>
  <p>查找附近兴趣点 · 天气 · 路径规划</p>
</div>

<div class="container">

  <!-- 选项卡 -->
  <div class="tabs">
    <div class="tab active" onclick="switchTab('nearby', event)">📍 附近搜索</div>
    <div class="tab" onclick="switchTab('route', event)">🚗 路径规划</div>
  </div>

  <!-- 附近搜索表单 -->
  <div class="card" id="panel-nearby">
    <h2>附近搜索</h2>
    <div class="form-row">
      <div class="form-group" style="flex:1; min-width:200px;">
        <label>地址</label>
        <input type="text" id="nearby-addr" placeholder="如: 北京市海淀区中关村">
      </div>
      <div class="form-group">
        <label>类型</label>
        <select id="nearby-type">
          <option value="餐厅">🍽 餐厅</option>
          <option value="咖啡">☕ 咖啡</option>
          <option value="医院">🏥 医院</option>
          <option value="美食">🍜 美食</option>
          <option value="购物">🛍 购物</option>
          <option value="加油站">⛽ 加油站</option>
          <option value="超市">🏪 超市</option>
        </select>
      </div>
      <div class="form-group">
        <label>&nbsp;</label>
        <button class="btn btn-primary" id="btn-nearby" onclick="searchNearby()">🔍 搜索</button>
      </div>
    </div>
    <div id="nearby-loading" style="display:none;margin-top:12px;color:var(--muted);">
      <span class="spinner" style="border-color:var(--primary);border-top-color:transparent;"></span> 查询中...
    </div>
  </div>

  <!-- 路径规划表单 -->
  <div class="card" id="panel-route" style="display:none;">
    <h2>路径规划</h2>
    <div class="form-row">
      <div class="form-group" style="flex:1;min-width:180px;">
        <label>起点</label>
        <input type="text" id="route-from" placeholder="如: 北京西站">
      </div>
      <div class="form-group" style="flex:1;min-width:180px;">
        <label>终点</label>
        <input type="text" id="route-to" placeholder="如: 天安门广场">
      </div>
      <div class="form-group">
        <label>出行方式</label>
        <select id="route-mode">
          <option value="driving">🚗 驾车</option>
          <option value="walking">🚶 步行</option>
          <option value="transit">🚌 公交</option>
          <option value="bicycling">🚲 骑行</option>
        </select>
      </div>
      <div class="form-group">
        <label>沿途POI</label>
        <select id="route-poi">
          <option value="餐厅">🍽 餐厅</option>
          <option value="加油站">⛽ 加油站</option>
          <option value="超市">🏪 超市</option>
          <option value="咖啡">☕ 咖啡</option>
          <option value="美食">🍜 美食</option>
        </select>
      </div>
      <div class="form-group">
        <label>&nbsp;</label>
        <button class="btn btn-primary" id="btn-route" onclick="searchRoute()">🚗 规划</button>
      </div>
    </div>
    <div id="route-loading" style="display:none;margin-top:12px;color:var(--muted);">
      <span class="spinner" style="border-color:var(--primary);border-top-color:transparent;"></span> 规划路线中...
    </div>
  </div>

  <!-- 结果区域 -->
  <div class="card result-section" id="result-section">
    <h2 id="result-title">查询结果</h2>
    <div class="info-bar" id="info-bar"></div>
    <div id="result-table-wrapper" style="overflow-x:auto;"></div>
    <div id="map"></div>
  </div>

</div>

<script>
  // 使用高德 JS API (需要你自己的 key)
  const AMAP_KEY = '{{ amap_key }}';
  let map = null;
  let markers = [];    // AMap.Marker 数组
  let polylines = [];  // AMap.Polyline 数组

  function initMap() {
    map = new AMap.Map('map', { zoom: 13 });
  }

  function clearOverlays() {
    markers.forEach(m => m.setMap(null));
    markers = [];
    polylines.forEach(p => p.setMap(null));
    polylines = [];
  }

  function addMarker(lng, lat, title, color) {
    const marker = new AMap.Marker({
      position: [lng, lat],
      title: title,
      icon: new AMap.Icon({
        size: new AMap.Size(24, 34),
        imageSize: new AMap.Size(24, 34),
        image: 'data:image/svg+xml,' + encodeURIComponent(
          '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="34">' +
          '<circle cx="12" cy="12" r="10" fill="' + color + '" stroke="#fff" stroke-width="2"/>' +
          '<path d="M12 22 L12 32 M8 28 L12 33 L16 28" stroke="' + color + '" stroke-width="3" fill="none"/>' +
          '</svg>'
        )
      })
    });
    marker.setMap(map);
    markers.push(marker);
    return marker;
  }

  function switchTab(tab, evt) {
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    evt.target.classList.add('active');
    document.getElementById('panel-nearby').style.display = tab === 'nearby' ? '' : 'none';
    document.getElementById('panel-route').style.display = tab === 'route' ? '' : 'none';
    document.getElementById('result-section').classList.remove('active');
  }

  async function searchNearby() {
    const addr = document.getElementById('nearby-addr').value.trim();
    const type = document.getElementById('nearby-type').value;
    if (!addr) return alert('请输入地址');

    const btn = document.getElementById('btn-nearby');
    btn.disabled = true;
    document.getElementById('nearby-loading').style.display = '';
    document.getElementById('result-section').classList.remove('active');

    try {
      const resp = await fetch('/api/nearby', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ address: addr, type: type })
      });
      const data = await resp.json();
      if (data.error) { alert(data.error); return; }

      document.getElementById('result-title').textContent = '📍 ' + addr + ' 附近的 ' + type;
      document.getElementById('info-bar').innerHTML =
        '<span>🏙 ' + data.city + '</span>' +
        '<span>🌤 ' + data.weather.weather + ' ' + data.weather.temperature + '℃</span>' +
        '<span>📍 坐标: ' + data.location.lng.toFixed(4) + ', ' + data.location.lat.toFixed(4) + '</span>';

      let html = '<table><thead><tr><th>#</th><th>名称</th><th>地址</th><th>距离(m)</th></tr></thead><tbody>';
      data.pois.forEach((p, i) => {
        html += '<tr><td>' + (i+1) + '</td><td>' + p.name + '</td><td>' + p.address + '</td><td>' + p.distance + '</td></tr>';
      });
      html += '</tbody></table>';
      document.getElementById('result-table-wrapper').innerHTML = html;

      // 地图
      clearOverlays();
      const center = data.location;
      map.setCenter([center.lng, center.lat]);
      map.setZoom(14);
      addMarker(center.lng, center.lat, addr, '#1890ff');
      data.pois.forEach(p => {
        const [lng, lat] = p.location.split(',').map(Number);
        addMarker(lng, lat, p.name, '#ff4d4f');
      });

      document.getElementById('result-section').classList.add('active');
    } finally {
      btn.disabled = false;
      document.getElementById('nearby-loading').style.display = 'none';
    }
  }

  async function searchRoute() {
    const from = document.getElementById('route-from').value.trim();
    const to = document.getElementById('route-to').value.trim();
    const mode = document.getElementById('route-mode').value;
    const poiType = document.getElementById('route-poi').value;
    if (!from || !to) return alert('请输入起点和终点');

    const btn = document.getElementById('btn-route');
    btn.disabled = true;
    document.getElementById('route-loading').style.display = '';
    document.getElementById('result-section').classList.remove('active');

    try {
      const resp = await fetch('/api/route', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ from: from, to: to, mode: mode, poi_type: poiType })
      });
      const data = await resp.json();
      if (data.error) { alert(data.error); return; }

      document.getElementById('result-title').textContent = '🚗 ' + from + ' → ' + to;
      document.getElementById('info-bar').innerHTML =
        '<span>🛣 总距离: ' + data.distance_km + ' km</span>' +
        '<span>⏱ 预计: ' + data.duration_min + ' 分钟</span>' +
        '<span>🚦 路况: ' + data.traffic + '</span>' +
        '<span>📍 沿途POI: ' + data.pois_along.length + ' 个</span>';

      // 导航步骤
      let html = '<table><thead><tr><th>#</th><th>导航指令</th><th>道路</th><th>距离</th></tr></thead><tbody>';
      data.steps.forEach((s, i) => {
        html += '<tr><td>' + (i+1) + '</td><td>' + s.instruction + '</td><td>' + s.road + '</td><td>' + s.distance + 'm</td></tr>';
      });
      html += '</tbody></table>';
      document.getElementById('result-table-wrapper').innerHTML = html;

      // 地图
      clearOverlays();
      if (data.waypoints && data.waypoints.length > 0) {
        const polyline = new AMap.Polyline({
          path: data.waypoints,
          strokeColor: '#1890ff',
          strokeWeight: 5,
          strokeOpacity: 0.8
        });
        polyline.setMap(map);
        polylines.push(polyline);
        map.setFitView([polyline]);
      } else {
        map.setCenter([data.origin_loc.lng, data.origin_loc.lat]);
        map.setZoom(12);
      }
      addMarker(data.origin_loc.lng, data.origin_loc.lat, '起点: ' + from, '#1890ff');
      addMarker(data.dest_loc.lng, data.dest_loc.lat, '终点: ' + to, '#52c41a');
      data.pois_along.forEach(p => {
        const [lng, lat] = p.location.split(',').map(Number);
        addMarker(lng, lat, p.name, '#fa8c16');
      });

      document.getElementById('result-section').classList.add('active');
    } finally {
      btn.disabled = false;
      document.getElementById('route-loading').style.display = 'none';
    }
  }
</script>
</body>
</html>"""


# ── Flask 应用 ──────────────────────────────────────────────────────────

def create_app(config_path: str = "config.json") -> Flask:
    """创建 Flask 应用."""
    app = Flask(__name__)
    api_key = load_api_key(config_path)

    @app.route("/")
    def index():
        return render_template_string(INDEX_HTML, amap_key=api_key)

    @app.route("/api/nearby", methods=["POST"])
    def api_nearby():
        """附近搜索 API."""
        data = request.get_json()
        if not data:
            return jsonify({"error": "请求体不能为空"}), 400

        address = data.get("address", "").strip()
        poi_type = data.get("type", "餐厅").strip()
        if not address:
            return jsonify({"error": "地址不能为空"}), 400

        try:
            report = run_nearby(api_key, address, poi_type)
        except RuntimeError as e:
            return jsonify({"error": str(e)}), 500

        return jsonify({
            "address": report.address,
            "city": report.city,
            "location": {"lng": report.location.lng, "lat": report.location.lat},
            "weather": {
                "weather": report.weather.weather if report.weather else "N/A",
                "temperature": report.weather.temperature if report.weather else "N/A",
            },
            "pois": [
                {
                    "name": p.name,
                    "address": p.address,
                    "location": p.location,
                    "distance": p.distance,
                }
                for p in report.pois
            ],
        })

    @app.route("/api/route", methods=["POST"])
    def api_route():
        """路径规划 API."""
        data = request.get_json()
        if not data:
            return jsonify({"error": "请求体不能为空"}), 400

        from_addr = data.get("from", "").strip()
        to_addr = data.get("to", "").strip()
        route_type = data.get("mode", "driving").strip()
        poi_type = data.get("poi_type", "餐厅").strip()

        if not from_addr or not to_addr:
            return jsonify({"error": "起点和终点不能为空"}), 400

        try:
            route = run_route(api_key, from_addr, to_addr, route_type, poi_type)
        except RuntimeError as e:
            return jsonify({"error": str(e)}), 500

        # 提取 waypoints 用于地图折线
        waypoints: list[dict[str, float]] = []
        for step in route.steps:
            if step.polyline:
                for coord in step.polyline.split(";"):
                    try:
                        lng_s, lat_s = coord.split(",")
                        waypoints.append({"lng": float(lng_s), "lat": float(lat_s)})
                    except (ValueError, IndexError):
                        pass

        traffic_map = {"0": "未知", "1": "畅通", "2": "缓行", "3": "拥堵", "4": "严重拥堵"}

        return jsonify({
            "origin": route.origin,
            "destination": route.destination,
            "origin_loc": {"lng": route.origin_location.lng, "lat": route.origin_location.lat},
            "dest_loc": {"lng": route.destination_location.lng, "lat": route.destination_location.lat},
            "route_type": route.route_type,
            "distance_km": f"{int(route.distance)/1000:.1f}",
            "duration_min": str(int(route.duration) // 60),
            "traffic": traffic_map.get(route.traffic_status, "N/A"),
            "waypoints": waypoints,
            "steps": [
                {
                    "instruction": s.instruction,
                    "road": s.road,
                    "distance": s.distance,
                    "duration": s.duration,
                }
                for s in route.steps
            ],
            "pois_along": [
                {
                    "name": p.name,
                    "address": p.address,
                    "location": p.location,
                    "distance": p.distance,
                    "type": p.poi_type,
                }
                for p in route.pois_along
            ],
        })

    return app
