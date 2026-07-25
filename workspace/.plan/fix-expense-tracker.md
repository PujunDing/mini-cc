# Plan: fix-expense-tracker

> Created: 2026-07-25

- [✓] 🔴 storage.js: 修复静默吞异常 → 损坏文件备份+报错，写入原子化（先写tmp再rename），Array.isArray校验
- [✓] 🔴 storage.js: getNextId 改用 reduce 避免长数组栈溢出
- [✓] 🔴 commands/list.js: CJK字符安全截断 + 修复padEnd对齐（引入简易字符宽度计算）
- [✓] 🟡 全局: 金额改用整数（分）存储，涉及 add/list/summary/delete 同步修改
- [✓] 🟡 commands/add.js: 描述/类别加校验；金额格式校验
- [✓] 🟡 commands/summary.js: 月份筛选增加年份维度，默认当年
- [✓] 🟡 commands/delete.js: parseInt浮点数截断修复 + radix显式
- [✓] 🟢 commands/budget.js: 空壳命令给出提示
- [✓] 🟢 index.js: 修复冗余 outputHelp 逻辑
- [✓] 🧪 全量回归验证所有命令
