# Plan: weather-cli-refactor

> Created: 2026-07-26

- [✓] 探索现有项目结构
- [✓] 调研 aqicn.org API 格式（需token，ENV配置）
- [✓] 调研 api.sunrise-sunset.org API 格式（无需token）
- [✓] 创建 commands/ 目录并重构 now/forecast 命令
- [✓] 实现 air-quality <city> 子命令
- [✓] 实现 sun <city> 子命令
- [✓] 重构 main.py 为入口+注册模式
- [✓] 更新/编写测试，使用 unittest.mock.patch
- [✓] 验证所有命令可正常运行
