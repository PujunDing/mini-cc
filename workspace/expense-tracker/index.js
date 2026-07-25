#!/usr/bin/env node

const { Command } = require('commander');
const { loadExpenses, saveExpenses, getNextId } = require('./storage');

const program = new Command();

program
  .name('expense-tracker')
  .description('命令行记账应用，记录日常开销')
  .version('1.0.0');

// ============ add 命令 ============
program
  .command('add')
  .description('添加一条支出记录')
  .requiredOption('-d, --description <desc>', '支出描述')
  .requiredOption('-a, --amount <amount>', '金额')
  .option('-c, --category <category>', '类别', '其他')
  .action((options) => {
    const amount = parseFloat(options.amount);
    if (isNaN(amount) || amount <= 0) {
      console.error('错误：金额必须是大于 0 的数字');
      process.exit(1);
    }

    const expenses = loadExpenses();
    const record = {
      id: getNextId(expenses),
      date: new Date().toISOString().slice(0, 10),
      description: options.description,
      amount: amount,
      category: options.category
    };

    expenses.push(record);
    saveExpenses(expenses);

    console.log(`✅ 支出已记录 (ID: ${record.id})`);
    console.log(`   日期: ${record.date} | 类别: ${record.category} | 描述: ${record.description} | 金额: ¥${record.amount.toFixed(2)}`);
  });

// ============ list 命令 ============
program
  .command('list')
  .description('列出所有支出记录')
  .option('-c, --category <category>', '按类别筛选')
  .action((options) => {
    let expenses = loadExpenses();

    if (options.category) {
      expenses = expenses.filter(e => e.category === options.category);
    }

    if (expenses.length === 0) {
      console.log('暂无支出记录。');
      return;
    }

    console.log(`\n📋 支出记录${options.category ? `（类别: ${options.category}）` : ''}：`);
    console.log('─'.repeat(65));
    console.log('ID   日期         类别       描述              金额');
    console.log('─'.repeat(65));

    expenses.forEach(e => {
      const id = String(e.id).padEnd(4);
      const date = e.date.padEnd(12);
      const category = (e.category || '').padEnd(10);
      const desc = (e.description || '').slice(0, 18).padEnd(18);
      const amount = `¥${e.amount.toFixed(2)}`;
      console.log(`${id} ${date} ${category} ${desc} ${amount}`);
    });

    console.log('─'.repeat(65));

    const total = expenses.reduce((sum, e) => sum + e.amount, 0);
    console.log(`共 ${expenses.length} 条记录，合计: ¥${total.toFixed(2)}\n`);
  });

// ============ summary 命令 ============
program
  .command('summary')
  .description('查看支出汇总')
  .option('-m, --month <month>', '按月份筛选 (1-12)')
  .action((options) => {
    let expenses = loadExpenses();

    if (options.month) {
      const month = parseInt(options.month);
      if (isNaN(month) || month < 1 || month > 12) {
        console.error('错误：月份必须是 1-12 之间的数字');
        process.exit(1);
      }
      const monthStr = String(month).padStart(2, '0');
      expenses = expenses.filter(e => e.date.slice(5, 7) === monthStr);
    }

    if (expenses.length === 0) {
      console.log('暂无支出记录。');
      return;
    }

    const total = expenses.reduce((sum, e) => sum + e.amount, 0);

    // 按类别汇总
    const categorySummary = {};
    expenses.forEach(e => {
      const cat = e.category || '其他';
      categorySummary[cat] = (categorySummary[cat] || 0) + e.amount;
    });

    console.log(`\n📊 支出汇总${options.month ? `（${options.month}月）` : '（全部）'}：`);
    console.log('─'.repeat(40));
    console.log('类别           金额          占比');
    console.log('─'.repeat(40));

    const sorted = Object.entries(categorySummary).sort((a, b) => b[1] - a[1]);
    sorted.forEach(([cat, sum]) => {
      const catPad = cat.padEnd(14);
      const amountPad = `¥${sum.toFixed(2)}`.padEnd(12);
      const pct = ((sum / total) * 100).toFixed(1) + '%';
      console.log(`${catPad} ${amountPad} ${pct}`);
    });

    console.log('─'.repeat(40));
    console.log(`总计: ¥${total.toFixed(2)}（${expenses.length} 条记录）\n`);
  });

// ============ delete 命令 ============
program
  .command('delete')
  .description('按 ID 删除一条支出记录')
  .requiredOption('-i, --id <id>', '要删除的记录 ID')
  .action((options) => {
    const id = parseInt(options.id);
    if (isNaN(id) || id <= 0) {
      console.error('错误：ID 必须是大于 0 的整数');
      process.exit(1);
    }

    const expenses = loadExpenses();
    const index = expenses.findIndex(e => e.id === id);

    if (index === -1) {
      console.error(`错误：未找到 ID 为 ${id} 的记录`);
      process.exit(1);
    }

    const removed = expenses.splice(index, 1)[0];
    saveExpenses(expenses);

    console.log(`🗑️  已删除记录 (ID: ${removed.id})`);
    console.log(`   日期: ${removed.date} | 类别: ${removed.category} | 描述: ${removed.description} | 金额: ¥${removed.amount.toFixed(2)}`);
  });

// ============ 解析命令行 ============
program.parse(process.argv);

// 如果没有子命令，显示帮助
if (!process.argv.slice(2).length) {
  program.outputHelp();
}
