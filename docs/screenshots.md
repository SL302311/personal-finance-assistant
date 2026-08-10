# 截图说明

应用各页面截图（开发服务器 + 已运行 uvicorn 后端的运行态）。

## 一期截图

| 文件 | 页面 | 说明 |
|---|---|---|
| ![首页](04-dashboard-full.png) | 首页 Dashboard | 余额卡片 + 收入/支出统计 + 月度趋势柱线图 + 分类占比饼图 + 最近账单 |
| ![账单](02-bills.png) | 账单列表 | 表格形式展示全部记录，支持编辑 / 删除（含二次确认） |
| ![记一笔](03-form.png) | 新增/编辑账单 | 收入支出切换、分类网格、日期选择、备注 |
| ![首屏](01-dashboard.png) | 首页首屏 | 视窗可见到的主要部分 |

## 二期截图

| 文件 | 页面 | 说明 |
|---|---|---|
| ![筛选账单](05-filtered-bills.png) | 账单 + 筛选 | 类型=支出 + 分类=餐饮，9 条记录命中，1/1 分页 |
| ![预算](06-budget.png) | 预算管理 | 2026-07 月度预算 ¥3000（已花 83%）；娱乐超额 126.6% 红色告警 |
| ![月度报表](07-monthly-report.png) | 月度报表 | 收支结余卡片、环比 39.5%、每日支出曲线、分类饼图、TOP5 大额 |
| ![设置](08-settings.png) | 设置页 | 分类管理（内置标记 / 禁用 / 删除）+ 新增分类 + CSV 导入导出 |
| ![记一笔二期](09-bill-form.png) | 记一笔表单 | 动态分类图标 + 本地日期 + 收入/支出切换 |

## 三期截图

| 文件 | 页面 | 说明 |
|---|---|---|
| ![账户](10-accounts.png) | 账户管理 | 顶部总资产渐变卡（含信用卡待还）+ 4 张账户卡片（含初始余额）+ 新增账户行 |
| ![转账](11-transfer.png) | 转账表单 + 历史 | 转账只变动两侧余额、不计入收支的说明 + 已填转账表单 + 一笔最近转账记录 |
| ![周期](12-recurring.png) | 周期账单规则 | 房租/视频会员/工资 三条规则（支出/收入混合）+ 「生成到期账单」按钮 + 新增规则表单 |
| ![首页三期](13-dashboard-accounts.png) | 首页带账户总览 | 余额卡片 + 总资产/信用卡待还/账户数 三卡 + 账户余额网格（各账户余额一眼可见） |

## 四期截图

| 文件 | 页面 | 说明 |
|---|---|---|
| ![自动化](14-automation.png) | 自动化 | 常用模板（早餐/地铁/午饭 卡）+ 自动分类规则列表（关键词+目标+优先级）+ 新增模板/规则表单 |
| ![记一笔四期](15-billform-template.png) | 记一笔 + 快捷模板 | 「⚡ 快捷模板」pill 按钮（点击一键带入金额/分类/账户/备注） + 类型切换 + 分类网格 |
| ![批量编辑](16-bills-batch.png) | 账单批量编辑 | 筛选栏含「全部对账」+ 表格勾选 3 条后弹出「已选 3 条」批量栏（改分类/改账户/标记已对账/标记未对账/复制所选/批量删除） |
| ![操作日志](17-operation-log.png) | 操作日志 | 「批量修改账单（1 笔）」条目 + 操作时间 + ↩ 回滚按钮（按提示确认即还原字段） |
| ![周期行内编辑](18-recurring-edit.png) | 周期规则行内编辑 | 第一条「工资」展开为行内编辑表单（名称/类型/金额/分类/账户/频率/下次日期 + 保存/取消），其余两条保持显示模式 |

## 颜色约定（六期修订）

- 支出：玫瑰红 `#C2413B`
- 收入：森林绿 `#16794C`
- 主品牌：深青绿 `#245B54`
- 点缀：铜金 `#A66F2B`
- 背景：纸感冷灰 `#F5F7F8`（面板 `#FFFFFF`、墨蓝文字 `#172033`）

财务工具采用「支出红、收入绿」的国内惯例；六期已从紫色渐变切换为深青绿 + 铜金点缀，整体走桌面工作台气质。

## 二期新增 UI 要点

- 账单页顶部筛选栏：日期范围 / 类型 / 分类 / 关键词 + 重置
- 表格多选 checkbox → 批量删除
- 预算页：使用率进度条，超额红色高亮
- 报表页：6 个数据卡片 + 每日支出面积图 + 分类甜甜圈 + 大额 TOP5
- 设置页：分类启用/禁用切换 + 新增分类表单 + CSV 导入导出按钮
- Toast 反馈（成功/错误提示）

## 三期新增 UI 要点

- 首页新增「总资产 / 信用卡待还 / 账户数」三卡 + 账户余额网格（跳转账户管理）
- 账户管理页：账户卡片编辑/启用停用/删除（被引用转停用）+ 转账表单 + 最近转账列表
- 周期账单页：规则表 + 「⚡ 生成到期账单」手动触发 + 新增规则（自定义频率需 interval_days）
- 账单页新增「全部账户」下拉筛选 + 表格新增「账户」列（图标 + 名称）
- 记一笔表单新增「归属账户」下拉，默认首个账户
- CSV 导出新增「账户」列；导入自动兼容 v2（无账户列 → 默认账户）
- 应用启动时自动 `run-due-recurring`（幂等：同日重复触发不会重复入账）

## 四期新增 UI 要点

- 自动化页：常用模板卡片网格（停用/删除）+ 自动分类规则列表（按优先级排）+ 「👁 预览命中」「⚡ 应用到未对账」+ 新增模板/规则表单
- 记一笔表单顶部「⚡ 快捷模板」：点击模板 pill → 一键带入类型/金额/分类/账户/备注，仅日期可选（适合早高峰/通勤等高频场景）
- 账单页：筛选栏新增「全部对账」下拉（仅未对账/已对账）；表格左侧 checkbox 多选 → 顶部批量栏（批量改分类/账户/标记已对账/未对账/复制所选/批量删除）
- 周期账单页：规则表新增「编辑」按钮 → 行内编辑表单（名称/类型/金额/分类/账户/频率/下次日期），保存即写回 next_date 与金额等
- 操作日志页：按时间倒序展示批量修改 / 规则应用 / 批量复制 三类动作，每条带「↩ 回滚」按钮（按 before_json 还原字段或按 created_ids 删除新建账单）
- 性能：所有页面 React.lazy 按需加载；ECharts 单独拆包且按需注册 bar/line/pie + 5 个组件（首屏主包 gzip 50KB，ECharts chunk 181KB 仅图表页加载）

## 五期截图（桌面 EXE）

> 以下为五期打包后 `release/personal-finance/personal-finance.exe` 的实测证据。窗口内 UI 与开发态一致，区别是它由原生 WebView 承载、数据落在 `%APPDATA%/PersonalFinance`。

| 文件 | 页面 | 说明 |
|---|---|---|
| ![桌面窗口](19-desktop-window.png) | 桌面软件窗口 | EXE 打开的原生窗口（标题「个人记账助手」），非浏览器标签页 |
| ![首次启动](20-first-run.png) | 首次启动 | 自动建库后的首页 Dashboard |
| ![数据目录](21-appdata-db.png) | 数据目录 | `%APPDATA%/PersonalFinance` 下的 `finance.db` 与 `logs/` |
| ![发布产物](22-release-folder.png) | 发布产物 | `release/personal-finance/` 文件夹结构（EXE + `_internal/`） |

### 五期新增要点

- 双击 `personal-finance.exe`：自动建库（无 DB 时）+ 启动后端（随机 127.0.0.1 端口）+ 打开原生 WebView 窗口。
- 后端在桌面模式下托管 `frontend/dist`，深链（如 `/dashboard`）回退 `index.html`，前端为 SPA。
- 数据全部落在用户目录 `%APPDATA%/PersonalFinance`，安装目录保持只读分发，可整目录备份迁移。
- 启动/运行日志写入 `%APPDATA%/PersonalFinance/logs/launcher.log`，便于排错。
- 普通「记一笔 / 改 / 删」写入操作日志并可回滚；模板按账户隔离；自动规则支持 5 种匹配模式 + 多关键词 OR。

## 六期截图（美术大改）

> 六期重做后的桌面应用界面。构图与设计 token 见 `README.md` 的「六期美术方案」与「六期完成情况」。运行时与五期桌面 EXE 一致：原 EXE 复用，无需重新打包（前端产物来自 `frontend/dist`，已重构建并嵌入）；新素材 `.ico` 16/32/48/64/128/256 多尺寸已生成，PyInstaller spec 同步嵌入。

| 文件 | 页面 | 说明 |
|---|---|---|
| ![首页](23-dashboard-redesign.png) | 首页 Dashboard | 深青绿墨蓝文字的品牌横幅 + 铜金书签点缀 + 3 卡资产摘要 + lucide `LayoutDashboard/Wallet/CreditCard/Vault` 等图标 + 状态栏带「桌面模式」徽标 |
| ![账单](24-bills-redesign.png) | 账单列表 | 一行筛选工具栏 + 桌面表格（行高 42px，对账状态用 `Check/Circle` 图标，账户列用 lucide `AccountIcon`，金额右对齐 + tabular-nums） |
| ![记一笔](25-bill-form-drawer.png) | 记一笔表单 | 支出/收入 segmented 用品牌色；分类紧凑卡片；归属账户下拉显示「名称（类型）」；保存按钮固定底部 |
| ![账户](26-accounts-redesign.png) | 账户管理 | 总资产深青绿横幅 + 账户卡片用 lucide `Banknote/Landmark/CreditCard/Smartphone/MessageCircle/Wallet` 区分类型；转账用 `ArrowLeftRight` 图标 |
| ![自动化](27-automation-redesign.png) | 自动化 | 左模板右规则，lucide `Zap/Bot` 标题；规则支持 contains/equals/startswith/endswith/regex 五种匹配模式 + 关键词逗号分隔 OR |
| ![设置](28-settings-redesign.png) | 设置 | lucide `Tags/Database/Archive` 图标分类管理 + CSV 导入导出 + 「数据备份与恢复」（立即备份 / 从 .db 恢复 / 备份列表）+ 「关于」（版本 / 库路径 / 备份目录 / 检查更新）|
| ![图标](29-app-icon.png) | App 图标 | 深青绿圆角方块 + 铜金书签 + 白账本线 + 增长线，覆盖 16/32/48/64/128/256 六尺寸 `.ico` |
| ![桌面](30-desktop-polished.png) | EXE 桌面 | 在 pywebview 原生窗口里跑出的同一界面；状态栏带桌面模式与本月收支 |
| ![报表](31-reports-redesign.png) | 月度报表 | 收支结余 + 每日支出（红色面积图）+ 分类占比（品牌色饼图）+ 大额 TOP |
| ![预算](32-budget-redesign.png) | 预算管理 | 月总预算进度条 + 分类预算网格，使用率按 `<80` / `80-100` / `>=100` 三色阈值（品牌 / 警示 / 支出红） |

### 六期新增 UI 要点

- **设计 token**：`index.css` 引入 Tailwind v4 `@theme`，统一 `--color-canvas/--color-panel/--color-ink/--color-ink-soft/--color-line/--color-brand/--color-income/--color-expense/--color-gold/--color-warn/--radius-card` 等变量，`html.dark` 占位为后续深色模式预留。
- **图标**：导航、按钮、状态指示统一 `lucide-react`（`BarChart3/Bot/History/LayoutDashboard/PanelLeftClose/PenLine/ReceiptText/Repeat/Settings/Target/TriangleAlert/Wallet` 与账户类型映射 `Banknote/Landmark/CreditCard/Smartphone/MessageCircle/Wallet`）。原 emoji 标题/装饰/切换全部清除，剩余 emoji 仅保留为用户自选分类图标（数据层）。
- **框架**：标题栏 48px + 侧边栏 220px 可折叠 + 状态栏 27px（桌面模式徽标 + 版本 + 本月支出/收入 + 总资产）。
- **桌面体验**：托盘常驻（关闭即最小化）+ 启动 splash；备份/恢复 UI（`/api/backup` + `/api/backups` + `/api/restore`）+ 「关于」+ 「检查更新」接口（无更新服务器时禁用）；自动更新仅「检查+URL」，不自动替换运行中的 EXE。
- **图标资源**：`desktop/app_icon.ico` 已生成 6 尺寸；PyInstaller spec `EXE.icon` 与 `datas` 同步嵌入 `_internal/desktop/app_icon.ico`。

### 七期更新（2026-07-28，已重截）

> 六期截图已重截以反映七期改动（截图脚本 `_tools_make_v6_shots.py` 同步给信用卡播种账单日/还款日与一笔还款）。

- **首页（23-dashboard-redesign.png）**：资产卡「总资产」→「净资产」（含信用卡负债）；新增「信用卡还款」区，展示本月应还 / 已还 / 待还 + 进度条 + 距还款日（示例：招行信用卡 账单日25 / 还款日10，应还 ¥880 / 已还 ¥400 / 待还 ¥480 / 距还款日 13 天）。
- **账户（26-accounts-redesign.png）**：资产总览改「净资产（各账户余额合计，含信用卡负债）」；信用卡卡片展示「账单日 X 日 / 还款日 X 日」；新增/编辑信用卡账户可填账单日与还款日。

### 八期截图（移动端原型）

> 移动壳运行模式：浏览器访问 `http://<host>/?mode=mobile`（或视口 ≤ 768px）即切换为底部 Tab 的移动壳。数据走 `localFinanceRepository`（IndexedDB）。下列截图用 `vite preview` 托管 `frontend/dist` + Playwright `is_mobile/has_touch` 模拟（390×844 @2x），通过 IndexedDB 注入样例数据（含一张已逾期的信用卡）。

| 文件 | 页面 | 说明 |
|---|---|---|
| ![移动首页](39-mobile-home.png) | 移动首页 | 净资产深青绿横幅（¥6,706.50）+ 本月收入/支出 + 信用卡「已逾期 3 天」红色告警 + 账户列表 + 最近账单 + 底部 5 Tab |
| ![记一笔](40-mobile-quickadd.png) | 移动记一笔 | 支出/收入 segmented + 大号金额输入 + 分类/账户/日期/备注 + 「保存并续记 / 保存并查看」两个大按钮 |
| ![账单](41-mobile-bills.png) | 移动账单列表 | 全部/支出/收入 过滤 chip + 卡片化账单列表 + 左滑删 |
| ![账户](42-mobile-accounts.png) | 移动账户 | 账户卡片（招商信用卡红色 -¥3,748.00 显示账单日/还款日）+ 新增账户表单 |
| ![设置](43-mobile-settings.png) | 移动设置 | JSON 备份「导出 / 导入」+ 「清空本地数据」（仅影响移动本机） |
| ![逾期告警](44-mobile-overdue.png) | 信用卡逾期特写 | 招商银行信用卡「已逾期 3 天（应还 ¥3,748.00）」，账单日 5 / 还款日 25，今日 2026-07-28 → 真实逾期不再跳到下个还款日 |

### 八期新增 UI 要点

- **运行模式**：`appMode.ts` 三级判定（Capacitor 原生平台 → 移动；`?mode=mobile` → 移动；视口 ≤ 768 → 移动；默认桌面）。`App.tsx` 在顶部早 return `MobileShell`，桌面壳路径保持不变。
- **数据访问层**：`FinanceRepository` 接口 + `httpFinanceRepository`（桌面，委托现有 `api`）+ `localFinanceRepository`（移动，IndexedDB）；`getRepository()` 按 appMode 返回。桌面壳 `App.tsx` 仍直接用 `api`，零侵入。
- **移动本地存储**：IndexedDB 两个对象库 `accounts` / `bills`；余额由 `opening_balance + 收入 - 支出` 实时计算；统计摘要（含信用卡还款状态）纯前端计算，零原生依赖。
- **逾期状态**：信用卡 `status` 五态 `unconfigured / not_due / due_today / overdue / paid`；`due_date` 锚定账单周期（`pd ≥ 账单日→同月 pd，否则下月 pd`）解决逾期跳未来的 bug；逾期 / 到期当天 / 距还款日 / 已还清各有独立徽标（含桌面与移动）。
- **随手记账**：移动「记一笔」支持「保存并续记」（清空金额/备注，保留类型/分类/账户/日期）以满足 2 次点击内连续记。
- **数据互通**：移动 JSON 备份字段与桌面数据库一致（accounts / bills / transfers / recurring_rules / templates），可移动端导出后再导入；桌面 CSV 导出照旧。
- **Capacitor 接入**：`mobile/capacitor.config.ts`（`webDir=../frontend/dist`）+ `package.json` 加入 `@capacitor/core` / `@capacitor/cli`（未安装，仅配置就绪）；`mobile/README.md` 给出用户本机打 APK 的完整命令。本沙箱不装 Android SDK / 不打 APK（缺 SDK 且 C 盘余量仅 27 GB），验收以移动模拟截图 = 模拟器证明 满足。

### 十期截图（产品发布）

> 十期是最终产品发布。截图覆盖桌面启动、导入中心、同步中心、净资产趋势、移动端首页/记账/同步。

| 文件 | 页面 | 说明 |
|---|---|---|
| ![桌面首页](45-desktop-launch.png) | 桌面首页 | 完整 Dashboard：品牌横幅、资产摘要、账款列表 |
| ![导入中心](46-import-preview.png) | 导入中心 | 上传文件后候选账单列表（支持行级勾选、分类编辑、账户选择、重复标记）|
| ![同步中心](47-sync-export.png) | 设置 → 同步中心 | 导出同步包 + 导入预览（dry-run 后确认）+ 自动备份 |
| ![净资产趋势](48-net-worth-trend.png) | 净资产趋势 | 四卡摘要（净资产/总资产/信用卡负债/快照期变动）+ 60 天趋势明细表 |
| ![移动首页](49-mobile-home.png) | 移动首页 | 底部 Tab（首页/账单/记一笔/账户/设置）+ 资产摘要 + 信用卡状态 |
| ![移动记账](50-mobile-add.png) | 移动记一笔 | 支出/收入 segmented + 金额 + 分类网格 + 保存按钮 |
| ![移动同步](51-mobile-sync.png) | 移动设置 | 同步包（Sync Package v2）导出/导入入口 |

### 九期新增 UI 要点

- **导入中心**：独立页面「导入中心」（侧栏「管理」分组），支持上传 CSV、支付宝/微信支付流水文本，自动解析出候选账单（日期 / 类型 / 金额 / 分类建议 / 可信度），确认后一次性写入 `bills` 表。分类建议基于关键词规则（餐饮/交通/购物/娱乐/工资/其他）+ 默认兜底，纯本地不接云端 AI。
- **同步中心**：设置新增「同步中心」区块。导出按钮调用 `GET /api/sync/export` 下载完整 Sync Package v1 JSON 文件（含 accounts、bills、transfers、recurring_rules、templates、categories）；导入按钮上传 .json → 按 uuid 合并（`updated_at` 较新者胜，跳过旧数据）。
- **净资产趋势**：独立页面「净资产趋势」，展示每日净资产快照（自动每日首次启动生成 / 手动生成），四卡摘要 + 趋势明细表（日期 / 净资产 / 总资产 / 信用卡负债 / 月收入 / 月支出）。60 天快照可回溯。
- **移动同步升级**：移动设置页「同步包（Sync Package v1）」导出/导入入口，格式与桌面一致，含 `device_id`、完整分类列表，支持桌面↔手机互通。
- **后端通用字段**：5 表（bills / accounts / transfers / recurring_rules / bill_templates）加 `uuid` / `created_at` / `updated_at` / `deleted_at`，启动时补 uuid 与唯一索引。新增 `/api/sync/export`、`/api/sync/import`、`/api/import/parse`、`/api/import/confirm`、`/api/net-worth/snapshot`、`/api/net-worth/snapshots` 6 个端点。