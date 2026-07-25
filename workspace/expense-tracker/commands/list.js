const { loadExpenses } = require('../storage');
const { truncate, padEndDisplay } = require('../utils/display');

function registerList(program) {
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

      const ID_W = 4;
      const DATE_W = 10;
      const CAT_W = 8;
      const DESC_W = 18;
      const AMT_W = 10;
      const LINE_W = ID_W + DATE_W + CAT_W + DESC_W + AMT_W + 8;

      console.log(`\n📋 支出记录${options.category ? `（类别: ${options.category}）` : ''}：`);
      console.log('─'.repeat(LINE_W));
      console.log(
        padEndDisplay('ID', ID_W) + ' ' +
        padEndDisplay('日期', DATE_W) + ' ' +
        padEndDisplay('类别', CAT_W) + ' ' +
        padEndDisplay('描述', DESC_W) + ' ' +
        padEndDisplay('金额', AMT_W)
      );
      console.log('─'.repeat(LINE_W));

      expenses.forEach(e => {
        const id = padEndDisplay(String(e.id), ID_W);
        const date = padEndDisplay(e.date, DATE_W);
        const category = padEndDisplay(e.category || '', CAT_W);
        const desc = padEndDisplay(truncate(e.description || '', DESC_W), DESC_W);
        const amount = padEndDisplay(`¥${(e.amount / 100).toFixed(2)}`, AMT_W);
        console.log(`${id} ${date} ${category} ${desc} ${amount}`);
      });

      console.log('─'.repeat(LINE_W));

      const total = expenses.reduce((sum, e) => sum + e.amount, 0);
      console.log(`共 ${expenses.length} 条记录，合计: ¥${(total / 100).toFixed(2)}\n`);
    });
}

module.exports = registerList;
