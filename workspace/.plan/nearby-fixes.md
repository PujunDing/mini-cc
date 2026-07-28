# Plan: nearby-fixes

> Created: 2026-07-28

- [✓] 🔴 P0: 修复 switchTab() 使用未定义全局 event (server.py:149)
- [✓] 🔴 P0: 修复 clearMarkers() 中 Polyline 清理逻辑 (server.py)
- [✓] 🔴 P0: 移除 config.json 中硬编码的 API Key，改用环境变量
- [✓] 🔴 P0: 修复 argparse._SubParsersAction 私有类型依赖 (cli.py:55,81)
- [ ] 🟡 P1: urlopen() 添加 timeout 参数防止永久阻塞 (api.py:23)
- [ ] 🟡 P1: 坐标解析添加格式校验防止单值解包崩溃 (api.py:40)
- [ ] 🟡 P1: safe_filename() 过滤 Windows 非法字符 (cli.py:47)
- [ ] 🟡 P1: DOM 操作添加 null 检查 (server.py 多处)
- [ ] 🟡 P1: 移除未使用的 RouteSearchResult 类或补充使用 (models.py:89)
- [ ] 🟢 P2: waypoints[:10] 魔法数字提取为常量 (api.py)
- [ ] 🟢 P2: 前端 fetch 添加 resp.ok 检查 (server.py HTML 模板)
- [ ] 🟢 P2: print → logging 模块替换 (cli.py)
- [ ] 📋 创建 nearby-fixes.md 记录修复清单
- [ ] 🧪 编写/运行 pytest 验证修复
