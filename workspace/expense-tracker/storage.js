const fs = require('fs');
const path = require('path');

const DATA_FILE = path.join(__dirname, 'expenses.json');
const TMP_FILE = DATA_FILE + '.tmp';
const BAK_FILE = DATA_FILE + '.bak';

// 加载数据
function loadExpenses() {
  try {
    if (!fs.existsSync(DATA_FILE)) {
      return [];
    }
    const raw = fs.readFileSync(DATA_FILE, 'utf-8').trim();
    if (raw === '') {
      return [];
    }
    const data = JSON.parse(raw);
    if (!Array.isArray(data)) {
      throw new Error('数据文件格式错误：期望 JSON 数组');
    }
    return data;
  } catch (err) {
    // 备份损坏文件，防止数据彻底丢失
    if (fs.existsSync(DATA_FILE)) {
      try {
        fs.copyFileSync(DATA_FILE, BAK_FILE);
        console.error(`⚠️  数据文件已损坏，已备份至: ${BAK_FILE}`);
      } catch (_) {
        // 备份失败也不影响后续流程
      }
    }
    console.error(`❌ 无法读取数据文件: ${err.message}`);
    console.error('   请检查 expenses.json 格式，或从 .bak 备份文件恢复。');
    process.exit(1);
  }
}

// 保存数据（原子写入：先写临时文件，再 rename）
function saveExpenses(expenses) {
  if (!Array.isArray(expenses)) {
    throw new Error('saveExpenses: 参数必须是数组');
  }
  const json = JSON.stringify(expenses, null, 2) + '\n';
  fs.writeFileSync(TMP_FILE, json, 'utf-8');
  fs.renameSync(TMP_FILE, DATA_FILE);
}

// 获取下一个 ID（使用 reduce 避免大数据量栈溢出）
function getNextId(expenses) {
  if (expenses.length === 0) return 1;
  const maxId = expenses.reduce((max, e) => Math.max(max, e.id), 0);
  return maxId + 1;
}

module.exports = { loadExpenses, saveExpenses, getNextId };
