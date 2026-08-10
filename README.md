# 个人记账助手 Personal Finance Assistant

本项目是一个本地优先的个人记账软件。当前主交付形态是 **Windows EXE 桌面应用**，移动端提供 **Android APK 侧载版本**；数据默认保存在本机，不依赖账号体系，也不再把项目定位成单独 HTML 页面。

当前版本：`10.0.0`

当前状态：**十期发布收口通过，可作为日常自用版本交付。** Windows EXE/zip 已用最新前端与后端重新打包并通过启动烟测；Android APK 已构建、签名校验通过，包版本为 `10.0.0`。移动端当前是 debug 签名侧载包，不是应用商店发布签名包。

## 当前定位

这个软件的方向是做一个能长期使用的个人账本：

- 本地可信：桌面端数据在 `%APPDATA%/PersonalFinance/finance.db`，移动端数据在应用内 IndexedDB。
- 桌面优先：Windows EXE 是当前主产品形态。
- 移动可用：Android APK 可离线记账，并通过 Sync Package v2 与桌面端手动互通。
- 账务语义正确：转账、信用卡还款不计入日常收支，金额按整数“分”存储。
- 发布收口优先：十期之后不再堆功能，先保证安装、启动、备份、恢复、同步和文档清楚可靠。

## 技术栈

| 层 | 技术 |
|---|---|
| 桌面端 | PyInstaller + 本地 FastAPI 后端 + 浏览器应用壳；pywebview 保留为实验模式 |
| 移动端 | Capacitor 6 + Android WebView + IndexedDB |
| 前端 | React 18 + TypeScript + Vite + Tailwind CSS 4 + ECharts + lucide-react |
| 后端 | FastAPI + SQLAlchemy 2 + Pydantic 2 |
| 数据库 | SQLite，金额按整数“分”存储 |
| 测试 | pytest + httpx；前端 `tsc -b` + `vite build`；Android Gradle build |

## 项目结构

```text
personal-finance/
├── backend/                 # FastAPI、账务模型、同步、导入、测试
├── frontend/                # React 桌面/移动共用前端
├── desktop/                 # Windows EXE 启动器、图标、打包脚本
├── mobile/                  # Capacitor / Android 工程
├── database/                # SQLite 初始化与迁移脚本
├── docs/                    # 用户指南、发布检查表、截图索引
├── release/                 # 当前可交付产物与校验和
└── personal-finance.spec    # PyInstaller 配置
```

## 快速使用

### Windows 桌面端

推荐直接运行安装器：

```text
release/personal-finance-v10.0.0-win64-installer.exe
```

安装器会安装到 `%LOCALAPPDATA%/Programs/PersonalFinance`，并创建桌面与开始菜单快捷方式。也可以使用免安装 zip：

```text
release/personal-finance-v10.0.0-win64.zip
```

也可以直接运行当前发布目录：

```text
release/personal-finance/personal-finance.exe
```

双击后会自动启动本地后端、打开桌面应用壳，并把数据写入：

```text
%APPDATA%/PersonalFinance/finance.db
%APPDATA%/PersonalFinance/logs/launcher.log
```

说明：当前 EXE 默认使用 Edge app 模式或系统浏览器应用壳打开本地界面，以避免冻结版 pywebview 启动不稳定。需要实验性原生 WebView 时可设置 `FINANCE_USE_PYWEBVIEW=1`。

### Android 移动端

当前 APK：

```text
release/mobile/personal-finance-v10.0.0-debug.apk
```

这是 debug 签名 APK，可直接侧载安装到 Android 手机或模拟器；暂未配置正式 keystore / 应用商店签名。

## 当前发布产物

| 产物 | 路径 | 状态 |
|---|---|---|
| Windows installer | `release/personal-finance-v10.0.0-win64-installer.exe` | 已生成，安装烟测通过 |
| Windows EXE 目录 | `release/personal-finance/personal-finance.exe` | 已重打包，启动烟测通过 |
| Windows zip | `release/personal-finance-v10.0.0-win64.zip` | 已生成 |
| Android APK | `release/mobile/personal-finance-v10.0.0-debug.apk` | `versionName=10.0.0`，签名校验通过 |
| 校验和 | `release/checksums.txt` | 覆盖 installer、EXE、zip、APK |
| 时间戳备份 | `release/pyi-final-20260728-170000/`、`release/personal-finance-v10.0.0-win64-final-20260728-170000.zip` | 保留用于追溯 |

## 构建与验证

本轮实测通过：

```bash
python -m pytest -q backend/tests
python -m compileall -q backend desktop database scripts
```

```bash
cd frontend
node ./node_modules/typescript/bin/tsc -b --pretty false
node ./node_modules/vite/bin/vite.js build
```

```bash
cd mobile
node ./node_modules/@capacitor/cli/bin/capacitor sync android
cd android
gradlew.bat assembleDebug --no-daemon
```

发布烟测结果：

| 项 | 结果 |
|---|---|
| 后端测试 | `71 passed, 1 warning` |
| 前端类型检查 | 通过 |
| 前端生产构建 | 通过，仅有图表 chunk 体积提示 |
| Python 语法检查 | 通过 |
| Capacitor sync | 通过 |
| Android `assembleDebug` | `BUILD SUCCESSFUL` |
| APK 签名校验 | v1/v2 scheme 通过 |
| APK 包信息 | `com.personalfinance.app`，`versionCode=10`，`versionName=10.0.0` |
| Windows EXE 烟测 | 进程启动并保持 12 秒，后端就绪，日志落地 |

## 当前功能

| 模块 | 功能 |
|---|---|
| 首页 | 余额、净资产、信用卡待还、本月收支、账户余额、趋势图、分类占比、最近账单 |
| 账单 | 筛选、搜索、分页、编辑、删除、批量修改、批量复制、对账状态 |
| 记一笔 | 收入/支出、金额、分类、账户、日期、备注、快捷模板 |
| 账户 | 现金、储蓄卡、信用卡、支付宝、微信、其他；启停、删除、转账 |
| 信用卡 | 账单日、还款日、本月应还、已还、待还、逾期提示 |
| 周期账单 | 每周、每月、每年、自定义周期，到期自动生成 |
| 自动化 | 常用模板、自动分类规则、规则预览、操作日志与回滚 |
| 预算报表 | 月预算、分类预算、月度复盘、每日支出、分类占比、大额支出 |
| 导入中心 | CSV / 支付宝 / 微信流水解析、分类建议、候选账单确认、重复检测 |
| 同步包 | Sync Package v2 JSON 导入导出，桌面与移动端按 uuid 安全合并 |
| 移动端 | 首页、账单、记一笔、账户、设置、同步包导入导出 |

## 数据与账务规则

- 金额在数据库中按整数“分”存储，API/前端显示为“元”。
- `Bill` 只表示收入/支出流水；`Transfer` 只影响账户余额，不进入收支统计。
- 信用卡还款使用转账语义，不应算作支出。
- 同步包使用 `sync_package_version = 2`，关联字段优先使用 uuid，导入时映射到本地数字 ID。
- 导入同步包前会做预览和备份；移动端导入按 uuid 合并，不清空本机数据。

## 设计规范

六期确立的视觉方向继续沿用：**Ledger Desk / 私人账本工作台**。

| 项 | 规范 |
|---|---|
| 主色 | 深青绿 `#245B54` |
| 点缀 | 铜金 `#A66F2B` |
| 支出 | `#C2413B` |
| 收入 | `#16794C` |
| 背景 | `#F5F7F8`，面板 `#FFFFFF` |
| 文字 | 墨蓝 `#172033` |
| 圆角 | 以 8px 为主 |
| 图标 | UI 使用 `lucide-react`，分类 emoji 仅作用户数据 |

## 文档与截图

| 文件 | 说明 |
|---|---|
| `docs/user-guide.md` | 安装、数据目录、备份恢复、桌面手机互通 |
| `docs/release-checklist.md` | 十期发布检查表与剩余人工验收项 |
| `docs/screenshots.md` | 截图索引 |
| `docs/45-51` | 十期桌面、导入、同步、净资产、移动端截图证据 |

## 阶段路线

| 期数 | 状态 | 主题 | 结果 |
|---|---|---|---|
| 一期 | 完成 | MVP | 账单 CRUD、首页统计、基础图表 |
| 二期 | 完成 | 可管理 | 筛选、预算、月报、分类、CSV |
| 三期 | 完成 | 账户体系 | 账户、转账、周期账单、账户余额 |
| 四期 | 完成 | 自动化 | 模板、自动规则、批量操作、操作日志 |
| 五期 | 完成 | 桌面化 | Windows EXE、AppData 数据目录、备份恢复 |
| 六期 | 完成 | 美术与桌面体验 | Ledger Desk 视觉、图标、托盘、截图重做 |
| 七期 | 完成 | 信用卡与净资产 | 还款语义、净资产文案、逾期修正 |
| 八期 | 完成 | 移动端验证 | Capacitor 原型、移动布局、离线 IndexedDB |
| 九期 | 完成 | 智能与同步 | 导入中心、Sync Package v2、净资产快照 |
| 十期 | 通过 | 产品发布版 | Windows EXE/zip 与 Android APK 均已产出并完成构建级验收 |

## 十期复核结论

结论：**通过，达到可交付自用版本。**

| 项 | 状态 |
|---|---|
| Windows 电脑端 | 最新 EXE 与 zip 已生成，规范路径可直接使用，启动烟测通过 |
| Android 移动端 | APK 已生成，版本号和签名校验通过，可侧载安装；未做应用商店签名 |
| 同步安全 | 桌面与移动端均使用 uuid 合并，避免数字 ID 错绑；导入前预览和备份已接入 |
| 构建验证 | pytest、compileall、tsc、vite build、Capacitor sync、Gradle assembleDebug 均通过 |
| 文档 | README、用户指南、发布检查表、校验和已更新到当前发布状态 |

仍建议发布后第一轮人工验收：在一台真实 Android 手机上安装 APK，跑“新建账单 → 导出同步包 → 桌面导入 → 重复导入”闭环；当前环境已完成构建级和静态烟测，但没有连接真机。