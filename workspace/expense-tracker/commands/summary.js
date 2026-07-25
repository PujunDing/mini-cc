const { loadExpenses } = require('../storage');
const { CENTS_PER_YUAN } = require('../constants');
const { padEndDisplay } = require('../utils/display');

function registerSummary(program) {
  program
    .command('summary')
    .description('查看支出汇总')
    .option('-m, --month <month>', '按月份筛选 (1-12)')
    .option('-y, --year <year>', '按年份筛选，默认当前年份', String(new Date().getFullYear()))
    .action((options) => {
      let expenses = loadExpenses();

      // 年份筛选
      const year = options.year;
      if (!/^\d{4}$/.test(year)) {
        console.error('错误：年份必须是 4 位数字（如 2025）');
        process.exit(1);
      }
      expenses = expenses.filter(e => e.date.slice(0, 4) === year);

      // 月份筛选
      if (options.month) {
        const month = parseInt(options.month, 10);
        if (isNaN(month) || month < 1 || month > 12) {
          console.error('错误：月份必须是 1-12 之间的数字');
          process.exit(1);
        }
        const monthStr = String(month).padStart(2, '0');
        expenses = expenses.filter(e => e.date.slice(5, 7) === monthStr);
      }

      if (expenses.length === 0) {
        const scope = options.month
          ? `${year}年${options.month}月`
          : `${year}年`;
        console.log(`暂无 ${scope} 的支出记录。`);
        return;
      }

      const total = expenses.reduce((sum, e) => sum + e.amount, 0);

      // 按类别汇总
      const categorySummary = {};
      expenses.forEach(e => {
        const cat = e.category || '其他';
        categorySummary[cat] = (categorySummary[cat] || 0) + e.amount;
      });

      // 标题
      const scope = options.month
        ? `${year}年${options.month}月`
        : `${year}年（全部）`;
      console.log(`\n📊 支出汇总（${scope}）：`);
      console.log('─'.repeat(44));
      console.log(
        padEndDisplay('类别', 14) + ' ' +
        padEndDisplay('金额', 14) + ' ' +
        '占比'
      );
      console.log('─'.repeat(44));

      const sorted = Object.entries(categorySummary).sort((a, b) => b[1] - a[1]);
      sorted.forEach(([cat, sum]) => {
        const catPad = padEndDisplay(cat, 14);
        const amtStr = `¥${(sum / CENTS_PER_YUAN).toFixed(2)}`;
        const amtPad = padEndDisplay(amtStr, 14);
        const pct = ((sum / total) * 100).toFixed(1) + '%';
        console.log(`${catPad} ${amtPad} ${pct}`);
      });

      console.log('─'.repeat(44));
      console.log(`总计: ¥${(total / CENTS_PER_YUAN).toFixed(2)}（${expenses.length} 条记录）\n`);
    });
}

module.exports = registerSummary;
