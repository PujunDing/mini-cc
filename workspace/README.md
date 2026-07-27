# gh-stats

> 📊 GitHub 仓库星标趋势分析工具

**gh-stats** 是一个命令行工具，通过 GitHub REST API 获取仓库的 Stars、Forks、Open Issues 等数据，支持单个仓库查询、多仓库对比以及柱状图可视化。

---

## 🚀 安装

```bash
# 克隆项目
git clone <repo-url> && cd gh-stats

# 安装依赖
pip install requests matplotlib
```

---

## 📖 使用

### 查询单个仓库

```bash
python -m gh_stats.cli repo octocat/Hello-World
```

输出示例：

```
==================================================
  📦  octocat/Hello-World
==================================================
  ⭐ Stars:        2,500
  🍴 Forks:        320
  🐛 Open Issues:  5
  📝 Description:  My first repository on GitHub!
  🔤 Language:     Python
==================================================
```

### 对比两个仓库

```bash
python -m gh_stats.cli compare facebook/react vuejs/vue
```

输出并列对比表格，高亮 Star 领先的一方。

### 生成柱状图

```python
from gh_stats.api import get_repo_stats
from gh_stats.plot import plot_star_comparison

repos = [
    get_repo_stats("facebook", "react"),
    get_repo_stats("vuejs", "vue"),
    get_repo_stats("angular", "angular"),
]
plot_star_comparison(repos, "stars.png")
# => 保存为 stars.png
```

---

## 📁 项目结构

```
gh-stats/
├── gh_stats/
│   ├── __init__.py
│   ├── api.py          # GitHub REST API 客户端
│   ├── cli.py          # argparse 命令行入口
│   └── plot.py         # matplotlib 柱状图生成
├── tests/
│   └── test_api.py     # 单元测试（mock API）
└── README.md
```

---

## 🧪 测试

```bash
python -m pytest tests/ -v
# 或
python -m unittest discover tests/
```

包含 3 个单元测试，覆盖：
- ✅ 正常 API 响应解析
- ✅ 404 仓库不存在
- ✅ 403 API 频率限制

---

## 🔧 技术栈

- **Python 3.10+**
- **requests** — HTTP 客户端
- **matplotlib** — 图表渲染
- **unittest.mock** — API Mock
