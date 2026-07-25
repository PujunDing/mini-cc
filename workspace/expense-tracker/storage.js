const fs = require('fs');
const path = require('path');

const DATA_FILE = path.join(__dirname, 'expenses.json');

// 加载数据
function loadExpenses() {
  try {
    if (!fs.existsSync(DATA_FILE)) {
      return [];
    }
    const data = fs.readFileSync(DATA_FILE, 'utf-8');
    return JSON.parse(data);
  } catch (err) {
    return [];
  }
}

// 保存数据
function saveExpenses(expenses) {
  fs.writeFileSync(DATA_FILE, JSON.stringify(expenses, null, 2), 'utf-8');
}

// 获取下一个 ID
function getNextId(expenses) {
  if (expenses.length === 0) return 1;
  return Math.max(...expenses.map(e => e.id)) + 1;
}

module.exports = { loadExpenses, saveExpenses, getNextId };
