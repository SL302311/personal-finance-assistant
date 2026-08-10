# Personal Finance Assistant

Personal Finance Assistant 是一款本地优先的个人记账软件，提供 Windows 桌面端和 Android 移动端。账本数据默认只保存在用户设备上，不需要账号。

## 当前版本

`v10.0.0`

## 功能

- 收入、支出、转账、分类、备注与账单搜索。
- 现金、银行卡、信用卡、支付宝、微信等账户管理。
- 信用卡账单日、还款日和待还金额提醒。
- 周期账单、常用模板与自动分类规则。
- 月度预算、收支趋势、分类占比与大额支出报表。
- CSV、支付宝和微信账单导入，含重复检测与确认流程。
- 桌面端与移动端通过 Sync Package v2 离线同步。

## 快速开始

### 日常使用

1. 创建现金、银行卡或信用卡账户。
2. 通过“记一笔”记录收入、支出或转账。
3. 在“预算”和“报表”中查看本月收支。
4. 需要换设备时，从“同步包”导出并在另一设备导入。

桌面端数据默认位于：

\`\`\`text
%APPDATA%/PersonalFinance/finance.db
\`\`\`

### 从源码开发运行

后端、前端和移动端分别位于 \`backend/\`、\`frontend/\` 和 \`mobile/\`。安装各目录声明的依赖后，可按对应的构建脚本运行或打包。

\`\`\`powershell
python -m pytest -q backend/tests
\`\`\`

## 版本记录

| 版本 | 主要内容 |
| --- | --- |
| v10.0.0 | Windows 桌面端、Android 离线侧载端、账单与账户管理、预算报表、导入中心和 Sync Package v2。 |

## 项目结构

\`\`\`text
backend/   FastAPI 数据与同步服务
frontend/  React 桌面/移动共用界面
mobile/    Capacitor Android 工程
desktop/   Windows 启动与打包脚本
database/  SQLite 初始化与迁移脚本
docs/      用户指南与补充说明
\`\`\`

## 数据规则

- 金额按“分”保存，界面按“元”显示。
- 转账和信用卡还款只影响账户余额，不计为日常收入或支出。
- 导入和同步前会提供预览；请先备份重要账本。

## 限制

- 当前移动端为 Android 侧载版本，不是应用商店发布版。
- 发布安装包不提交到此仓库。
