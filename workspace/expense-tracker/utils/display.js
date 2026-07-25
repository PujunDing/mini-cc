/**
 * 显示工具：处理 CJK 字符宽度和安全截断
 */

// 判断是否为 CJK 全角字符（中文、日文、韩文等，占 2 个等宽列宽）
function isCJK(cp) {
  return (
    (cp >= 0x1100 && cp <= 0x115f) ||   // Hangul Jamo
    (cp >= 0x2329 && cp <= 0x232a) ||   // 左右尖括号
    (cp >= 0x2e80 && cp <= 0x303e) ||   // CJK 部首补充 .. 康熙部首
    (cp >= 0x3040 && cp <= 0x33bf) ||   // 日文假名 .. CJK 兼容
    (cp >= 0x3400 && cp <= 0x4dbf) ||   // CJK 扩展 A
    (cp >= 0x4e00 && cp <= 0xa4cf) ||   // CJK 统一表意文字 .. 彝文
    (cp >= 0xac00 && cp <= 0xd7af) ||   // Hangul Syllables
    (cp >= 0xf900 && cp <= 0xfaff) ||   // CJK 兼容表意文字
    (cp >= 0xfe10 && cp <= 0xfe19) ||   // 竖排形式
    (cp >= 0xfe30 && cp <= 0xfe6f) ||   // CJK 兼容形式
    (cp >= 0xff00 && cp <= 0xff60) ||   // 全角 ASCII
    (cp >= 0xffe0 && cp <= 0xffe6) ||   // 全角符号
    (cp >= 0x1f300 && cp <= 0x1f64f) || // Emoji / Misc Symbols
    (cp >= 0x1f680 && cp <= 0x1f6ff) || // Transport / Map
    (cp >= 0x20000 && cp <= 0x2fffd) || // CJK 扩展 B+
    (cp >= 0x30000 && cp <= 0x3fffd)     // CJK 扩展 G+
  );
}

// 计算字符串的等宽显示宽度
function displayWidth(str) {
  let width = 0;
  for (const ch of String(str)) {
    const cp = ch.codePointAt(0);
    width += isCJK(cp) ? 2 : 1;
  }
  return width;
}

// 安全截断：按码点截断，不会在多字节字符中间切断
function truncate(str, maxDisplayWidth) {
  const chars = Array.from(String(str));
  let result = '';
  let width = 0;
  for (const ch of chars) {
    const chWidth = isCJK(ch.codePointAt(0)) ? 2 : 1;
    if (width + chWidth > maxDisplayWidth) break;
    result += ch;
    width += chWidth;
  }
  return result;
}

// 按显示宽度 padEnd
function padEndDisplay(str, targetWidth, padChar = ' ') {
  const currentWidth = displayWidth(str);
  if (currentWidth >= targetWidth) return str;
  return str + padChar.repeat(targetWidth - currentWidth);
}

module.exports = { displayWidth, truncate, padEndDisplay, isCJK };
