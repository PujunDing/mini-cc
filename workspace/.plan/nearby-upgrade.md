# Plan: nearby-upgrade

> Created: 2026-07-28

- [✓] Refactor to src/: models.py, api.py, cli.py, server.py; near.py as entry
- [✓] Add route command: geocode both → path planning → POI along route
- [✓] Add serve command: Flask web page with tabs, map markers, polylines
- [✓] Create near.py entry point
- [▸] Test imports and CLI flow
- [ ] Configure schedule_cron: 30 8 * * * daily commute reminder
- [ ] Cleanup: old nearby/ directory and request_shutdown subagents
