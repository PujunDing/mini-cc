const { loadExpenses, saveExpenses } = require('../storage');
const { CENTS_PER_YUAN } = require('../constants');

function registerDelete(program) {
  program
    .command('delete')
    .description('按 ID 删除一条支出记录')
    .requiredOption('-i, --id <id>', '要删除的记录 ID')
    .action((options) => {
      const id = Number(options.id);
      if (!Number.isInteger(id) || id <= 0) {
        console.error('错误：ID 必须是正整数');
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
      console.log(`   日期: ${removed.date} | 类别: ${removed.category} | 描述: ${removed.description} | 金额: ¥${(removed.amount / CENTS_PER_YUAN).toFixed(2)}`);
    });
}

module.exports = registerDelete;
