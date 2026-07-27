# weather-cli

一个纯 Python 命令行天气查询工具，零外部依赖，使用标准库即可运行。

## 功能

| 子命令 | 说明 | API |
|---|---|---|
| `now <城市>` | 当前天气（温度、体感、湿度、风速、气压等） | [wttr.in](https://wttr.in) |
| `forecast <城市>` | 未来 3 天预报（温度范围、天气、日出日落、月相） | [wttr.in](https://wttr.in) |
| `air-quality <城市>` | 空气质量指数 AQI（PM2.5、PM10、O₃、NO₂、SO₂、CO） | [aqicn.org](https://aqicn.org) |
| `sun <城市>` | 日出日落时间（含民用/航海/天文晨昏蒙影、昼长） | [sunrise-sunset.org](https://sunrise-sunset.org) |

所有命令均支持 `--json` 输出原始 JSON 数据，方便脚本处理。

## 安装

```bash
# 克隆仓库
git clone <repo-url>
cd mini-cc/workspace

# 无需 pip install，直接运行（零依赖）
python -m weather_cli.main now Beijing
```

> **依赖**：Python 3.7+，仅使用标准库（`argparse`、`urllib`、`json`、`datetime` 等）。

## 用法

### 查看帮助

```bash
python -m weather_cli.main --help
python -m weather_cli.main now --help
python -m weather_cli.main sun --help
```

### 当前天气

```bash
python -m weather_cli.main now Shanghai
python -m weather_cli.main now "New York"
python -m weather_cli.main now Tokyo --json
```

输出示例：

```
🌍  Current Weather
├─ Temperature : 30°C  (feels like 34°C)
├─ Condition   : Patchy rain nearby
├─ Humidity    : 63%
├─ Wind        : 4 km/h  SSE
├─ Pressure    : 1007 mb
├─ Visibility  : 9 km
├─ UV Index    : 5
└─ Cloud       : 73%
```

### 天气预报

```bash
python -m weather_cli.main forecast Beijing
python -m weather_cli.main forecast London --json
```

输出示例：

```
📋  3-Day Forecast
───────────────────────────────────

📅  2026-07-26
├─ Avg Temp    : 29°C  (min 26 / max 34)
├─ Condition   : Partly Cloudy
├─ Sunrise     : 05:07 AM
├─ Sunset      : 07:35 PM
└─ Moon Phase  : Waxing Gibbous
```

### 空气质量

```bash
# 需要先设置 AQICN_TOKEN 环境变量
export AQICN_TOKEN="your-token-here"       # Linux / macOS
set AQICN_TOKEN=your-token-here            # Windows CMD
$env:AQICN_TOKEN="your-token-here"         # Windows PowerShell

python -m weather_cli.main air-quality Beijing
python -m weather_cli.main air-quality Shanghai --json
```

输出示例：

```
💨  Air Quality — Beijing
├─ AQI         : 85  (🟡 Moderate)
├─ PM2.5       : 42.0 ug/m3
├─ PM10        : 58.0 ug/m3
├─ Ozone       : 30.0 ug/m3
├─ NO2         : 25.0 ug/m3
├─ SO2         : 8.0 ug/m3
├─ CO          : 0.8 ug/m3
└─ Temperature : 22.0 C
```

AQI 等级颜色标识：

| AQI 范围 | 等级 | 图标 |
|---|---|---|
| 0–50 | Good | 🟢 |
| 51–100 | Moderate | 🟡 |
| 101–150 | Unhealthy for Sensitive | 🟠 |
| 151–200 | Unhealthy | 🔴 |
| 201–300 | Very Unhealthy | 🟣 |
| >300 | Hazardous | 🟤 |

### 日出日落

```bash
python -m weather_cli.main sun Beijing
python -m weather_cli.main sun Beijing --date 2026-08-01
python -m weather_cli.main sun Paris --json
```

输出示例：

```
🌅  Sun Times — Beijing, China
├─ Latitude    : 39.929
├─ Longitude   : 116.388
├─ Sunrise     : 05:05:56
├─ Sunset      : 19:36:05
├─ Solar Noon  : 12:21:00
├─ Day Length  : 14h 30m 09s
├─ Civil Twilight Begin : 04:36:38
├─ Civil Twilight End   : 20:05:23
├─ Nautical Twilight Begin : 03:58:25
├─ Nautical Twilight End   : 20:43:36
├─ Astronomical Twilight Begin : 03:15:56
└─ Astronomical Twilight End   : 21:26:05
```

`--date` 参数格式为 `YYYY-MM-DD`，不指定则默认查询当天。

## API Token 配置

`air-quality` 命令需要 [aqicn.org](https://aqicn.org/data-platform/token/) 的 API token（免费注册即可获取）。其他命令无需 token。

将此 token 设置为环境变量 `AQICN_TOKEN`：

**Linux / macOS：**
```bash
export AQICN_TOKEN="your-token-here"
```

**Windows CMD：**
```cmd
set AQICN_TOKEN=your-token-here
```

**Windows PowerShell：**
```powershell
$env:AQICN_TOKEN="your-token-here"
```

## 项目结构

```
weather_cli/
├── __init__.py           # 包元信息
├── main.py               # CLI 入口，argparse 子命令注册与分发
├── api.py                # HTTP 请求层（wttr.in / aqicn / sunrise-sunset）
├── formatters.py         # 格式化输出（人类可读树形 + JSON）
└── commands/
    ├── __init__.py       # 导出所有 register_* 函数
    ├── now.py            # now 子命令
    ├── forecast.py       # forecast 子命令
    ├── air_quality.py    # air-quality 子命令
    └── sun.py            # sun 子命令

tests/
└── test_weather.py       # 单元测试（unittest + mock）
```

### 架构说明

- **`main.py`**：使用 `argparse` 子命令模式，每个子命令通过 `parser.set_defaults(func=execute)` 绑定处理函数，`main()` 调用 `args.func(args)` 分发。
- **`api.py`**：封装所有 HTTP 请求，使用 `urllib.request` 零依赖调用三个外部 API。
- **`formatters.py`**：将原始 API 数据格式化为树形结构的人类可读输出（支持 emoji 和安全回退），以及 JSON 美化输出。
- **`commands/`**：每个子命令一个模块，包含 `register(subparsers)` 注册函数和 `execute(args)` 执行函数，职责清晰。

## 运行测试

```bash
# 运行全部测试
python -m unittest discover tests -v

# 运行单个测试文件
python -m unittest tests.test_weather -v
```

测试覆盖：
- **Formatters**：格式化输出内容、缺失字段容错
- **API**：正常响应、HTTP 错误、API 状态异常
- **Commands**：执行返回码（0/1）、`--json` 标志
- **Main**：`main()` 全流程分发、参数传递

所有 HTTP 调用均通过 `unittest.mock.patch` 模拟，无需联网即可运行。

## 错误处理

| 场景 | 行为 |
|---|---|
| 城市名无效 / 网络错误 | 输出 `Error: ...` 到 stderr，退出码 1 |
| `AQICN_TOKEN` 未设置 | 提示用户设置环境变量及获取地址 |
| API 返回异常状态 | 输出具体 API 错误信息 |
| 缺失字段 | 显示 `?` 占位 |

## 许可证

MIT
