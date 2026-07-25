#!/usr/bin/env node

const { Command } = require('commander');

const registerAdd = require('./commands/add');
const registerList = require('./commands/list');
const registerSummary = require('./commands/summary');
const registerDelete = require('./commands/delete');
const registerBudget = require('./commands/budget');

const program = new Command();

program
  .name('expense-tracker')
  .description('命令行记账应用，记录日常开销')
  .version('1.1.0');

// 注册所有子命令
registerAdd(program);
registerList(program);
registerSummary(program);
registerDelete(program);
registerBudget(program);

// 如果没有子命令，显示帮助
const args = process.argv.slice(2);
if (args.length === 0) {
  program.outputHelp();
} else {
  program.parse(process.argv);
}
