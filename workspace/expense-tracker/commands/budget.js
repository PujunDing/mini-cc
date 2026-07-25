const { loadExpenses } = require('../storage');
const { CATEGORIES, CENTS_PER_YUAN } = require('../constants');

function registerBudget(program) {
  program
    .command('budget')
    .description('预算管理（设置和查看月度预算）')
    .action(() => {
      console.log('⏳ 预算管理功能尚未实现，敬请期待。');
      console.log(`   支持的类别: ${CATEGORIES.join('、')}`);
    });
}

module.exports = registerBudget;
