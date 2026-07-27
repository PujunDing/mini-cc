require('dotenv').config();
const express = require('express');
const path = require('path');

const app = express();
const PORT = process.env.PORT || 3000;

// ── Cache ──────────────────────────────────────────────────────────
const cache = new Map();
const CACHE_TTL = 5 * 60 * 1000; // 5 minutes

function getCached(key) {
  const entry = cache.get(key);
  if (!entry) return null;
  if (Date.now() - entry.timestamp > CACHE_TTL) {
    cache.delete(key);
    return null;
  }
  return entry.data;
}

function setCache(key, data) {
  cache.set(key, { data, timestamp: Date.now() });
}

// ── HTTP helper ────────────────────────────────────────────────────
async function fetchJSON(url) {
  const resp = await fetch(url, {
    headers: { 'User-Agent': 'weather-web/1.0' },
    signal: AbortSignal.timeout(15000),
  });
  if (!resp.ok) throw new Error(`HTTP ${resp.status} from upstream`);
  return resp.json();
}

// ── Upstream APIs ──────────────────────────────────────────────────

async function fetchWeatherData(city) {
  const url = `https://wttr.in/${encodeURIComponent(city)}?format=j1`;
  return fetchJSON(url);
}

async function fetchAirQuality(city) {
  const token = process.env.AQICN_TOKEN;
  if (!token) {
    throw new Error(
      'AQICN_TOKEN not configured on server. ' +
      'Get a free token at https://aqicn.org/data-platform/token/'
    );
  }
  const url = `https://api.waqi.info/feed/${encodeURIComponent(city)}/?token=${token}`;
  const resp = await fetchJSON(url);
  if (resp.status !== 'ok') {
    throw new Error(`AQICN API error: ${resp.data || 'unknown error'}`);
  }
  return resp.data;
}

async function fetchSunTimes(city) {
  // First geocode city via wttr.in
  const weather = await fetchWeatherData(city);
  const nearest = (weather.nearest_area && weather.nearest_area[0]) || {};
  const lat = parseFloat(nearest.latitude || 0);
  const lng = parseFloat(nearest.longitude || 0);
  const areaName = (nearest.areaName && nearest.areaName[0] && nearest.areaName[0].value) || city;
  const countryName = (nearest.country && nearest.country[0] && nearest.country[0].value) || '';

  const url = `https://api.sunrise-sunset.org/json?lat=${lat}&lng=${lng}&date=today&formatted=0`;
  const resp = await fetchJSON(url);
  if (resp.status !== 'OK') {
    throw new Error(`Sunrise-sunset API error: ${resp.status}`);
  }

  return {
    location: { lat, lng, city: areaName, country: countryName },
    sun_times: resp.results,
  };
}

// ── API Routes ─────────────────────────────────────────────────────

app.get('/api/weather/:city', async (req, res) => {
  try {
    const city = req.params.city;
    const cacheKey = `weather:${city}`;
    const cached = getCached(cacheKey);
    if (cached) return res.json({ ...cached, from_cache: true });

    const data = await fetchWeatherData(city);
    const current = (data.current_condition && data.current_condition[0]) || {};
    const result = { city, current };
    setCache(cacheKey, result);
    res.json(result);
  } catch (err) {
    res.status(502).json({ error: err.message });
  }
});

app.get('/api/forecast/:city', async (req, res) => {
  try {
    const city = req.params.city;
    const cacheKey = `forecast:${city}`;
    const cached = getCached(cacheKey);
    if (cached) return res.json({ ...cached, from_cache: true });

    const data = await fetchWeatherData(city);
    const forecast = data.weather || [];
    const result = { city, forecast };
    setCache(cacheKey, result);
    res.json(result);
  } catch (err) {
    res.status(502).json({ error: err.message });
  }
});

app.get('/api/air/:city', async (req, res) => {
  try {
    const city = req.params.city;
    const cacheKey = `air:${city}`;
    const cached = getCached(cacheKey);
    if (cached) return res.json({ ...cached, from_cache: true });

    const data = await fetchAirQuality(city);
    const result = { city, air_quality: data };
    setCache(cacheKey, result);
    res.json(result);
  } catch (err) {
    res.status(502).json({ error: err.message });
  }
});

app.get('/api/sun/:city', async (req, res) => {
  try {
    const city = req.params.city;
    const cacheKey = `sun:${city}`;
    const cached = getCached(cacheKey);
    if (cached) return res.json({ ...cached, from_cache: true });

    const result = await fetchSunTimes(city);
    setCache(cacheKey, result);
    res.json(result);
  } catch (err) {
    res.status(502).json({ error: err.message });
  }
});

// ── Static frontend ────────────────────────────────────────────────
app.use(express.static(path.join(__dirname, '..', 'templates')));

// ── Health check ───────────────────────────────────────────────────
app.get('/health', (_req, res) => {
  res.json({ status: 'ok', uptime: process.uptime() });
});

// ── Start ──────────────────────────────────────────────────────────
app.listen(PORT, () => {
  console.log(`🌤️  Weather Web Server running at http://localhost:${PORT}`);
  if (!process.env.AQICN_TOKEN) {
    console.warn('⚠️  AQICN_TOKEN not set — /api/air/:city will return errors.');
  }
});
