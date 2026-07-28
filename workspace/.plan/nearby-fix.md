# Plan: nearby-fix

> Created: 2026-07-28

- [ ] 创建 src/models.py — 数据模型（无未使用的 RouteSearchResult）
- [ ] 创建 src/api.py — HTTP 请求 + timeout + 重试机制
- [ ] 创建 src/cli.py — CLI 入口 + logging 系统
- [ ] 创建 src/server.py — Flask Web + 修复 switchTab/Polyline JS
- [ ] 创建 src/__init__.py — 包初始化
- [ ] 创建 requirements.txt
- [ ] 更新 config.json 添加项目配置（radius/offset/timeout）
- [ ] 验证整体结构并测试
