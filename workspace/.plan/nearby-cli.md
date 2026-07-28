# Plan: nearby-cli

> Created: 2026-07-28

- [✓] 连接高德 MCP，确认可用工具（geocode, POI搜索, 天气）
- [✓] 创建 git worktree nearby-feature 隔离开发环境
- [✓] 实现 CLI 入口：argparse 解析地址和兴趣类型参数
- [✓] 实现 geocode 模块：调用高德 REST API 将地址转为坐标
- [✓] 实现 POI 搜索模块：根据坐标和兴趣类型搜索附近
- [✓] 实现天气查询模块：根据坐标查询当前天气
- [✓] 实现 Markdown 报告生成，保存为 {地址}_report.md
- [✓] 集成测试：端到端跑通并验证报告输出
- [✓] 设置 schedule_cron 0 * * * * 每小时提醒检查服务
