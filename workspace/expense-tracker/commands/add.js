const { loadExpenses, saveExpenses, getNextId } = require('../storage');
const { CATEGORIES, CENTS_PER_YUAN } = require('../constants');

function registerAdd(program) {
  program
    .command('add')
    .description('添加一条支出记录')
    .requiredOption('-d, --description <desc>', '支出描述')
    .requiredOption('-a, --amount <amount>', '金额（元），支持小数如 12.50')
    .option('-c, --category <category>', '类别', '其他')
    .action((options) => {
      // --- 金额校验 ---
      const amountYuan = Number(options.amount);
      if (isNaN(amountYuan) || amountYuan <= 0) {
        console.error('错误：金额必须是大于 0 的数字');
        process.exit(1);
      }
      if (!Number.isFinite(amountYuan)) {
        console.error('错误：金额不能为无穷大');
        process.exit(1);
      }
      // 最多两位小数
      if (!/^\d+(\.\d{1,2})?$/.test(options.amount.trim())) {
        console.error('错误：金额最多支持两位小数');
        process.exit(1);
      }
      const amountCents = Math.round(amountYuan * CENTS_PER_YUAN);
      if (amountCents <= 0) {
        console.error('错误：金额过小，至少 0.01 元');
        process.exit(1);
      }

      // --- 描述校验 ---
      const description = options.description.trim();
      if (!description) {
        console.error('错误：描述不能为空');
        process.exit(1);
      }
      if (description.length > 200) {
        console.error('错误：描述不能超过 200 个字符');
        process.exit(1);
      }

      // --- 类别校验 ---
      const category = options.category.trim();
      if (!CATEGORIES.includes(category)) {
        console.error(`警告：类别 "${category}" 不在预设类别中`);
        console.error(`预设类别: ${CATEGORIES.join('、')}`);
        console.error('仍将使用你输入的类别，但建议使用标准类别以便统计。');
      }

      const expenses = loadExpenses();
      const record = {
        id: getNextId(expenses),
        date: new Date().toISOString().slice(0, 10),
        description,
        amount: amountCents,
        category
      };

      expenses.push(record);
      saveExpenses(expenses);

      console.log(`✅ 支出已记录 (ID: ${record.id})`);
      console.log(`   日期: ${record.date} | 类别: ${record.category} | 描述: ${record.description} | 金额: ¥${(amountCents / CENTS_PER_YUAN).toFixed(2)}`);
    });
}

module.exports = registerAdd;
