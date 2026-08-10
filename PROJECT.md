# 第十期实施规划（产品发布版）

> 本文件是十期对话入口。范围、验收标准以 README「十期最终交付规划」(443-508 行) 为权威来源；本文件把方案落成**已决策、可执行的颗粒度任务**，并记录本沙箱的环境约束与取舍。
> 完成每期后只动 README 三处（阶段路线 / 当前复核结论 / 下一期方案），不在此堆长段。

---

## 1. 目标与范围

- **主题**：让个人记账助手可以被普通用户直接安装使用 — Windows EXE 可直接运行，Android APK 可安装记账，桌面和手机之间可手动同步，用户知道数据在哪里、怎么备份、怎么恢复。
- **不再扩展新功能**，专注同步安全、重新打包、APK 构建、文档、截图和验收包。
- **沙箱约束**：无 Android SDK（仅余 27GB、不自动装），APK 在本地构建验证、本沙箱只做配置+文档。

## 2. 关键技术决策（已决）

| 决策点 | 结论 | 理由 / 约束 |
|---|---|---|
| Sync Package v2 | 用 `account_uuid`/`template_uuid`/`from_account_uuid`/`to_account_uuid` 替代整数 ID；导入先建 uuid→本地 ID 映射 | **已在本会话实施**（sync.py `version=2`） |
| 移动安全合并 | `localFinanceRepository.importData` 从清空+批量改 uuid 合并（按 `updated_at` 比较） | **已在本会话实施** |
| 导入 preview/dry-run | `POST /api/sync/preview` 返回统计但不 commit | **已在本会话实施** |
| CSV 负数金额 | `_clean_amount` 返回带符号值，负数→支出取绝对值 | **已在本会话实施** |
| APK 构建 | 本沙箱不打 APK（无 Android SDK）；在用户本机执行 `mobile/README.md` 步骤 | 同八期约束 |
| EXE 重打包 | `desktop/build_exe.ps1` 执行，产物 `release/personal-finance/personal-finance.exe` | 需用最新 `frontend/dist` |

## 3. 验收标准映射（对应 README 497-506）

| 验收项 | 落点任务 |
|---|---|
| 电脑端解压双击可用 | T5（EXE 重打包） |
| APK 可安装记账 | T6（APK 构建） |
| 同步正确性 | T1（v2）+ T8 回归测试 |
| 数据安全 | T2（import 自动备份）+ T1（移动安全合并） |
| 发布质量 | T8（pytest/tsc/vite build/EXE 烟测/APK 烟测） |
| 交付可理解 | T7（文档+截图+校验和） |

## 4. 颗粒度任务拆解（依赖顺序）

| ID | 任务 | 关键动作 | 状态 |
|---|---|---|---|
| **T1** | 同步包 v2 + 安全合并 | sync.py 导出含 `account_uuid` 关联字段；导入先建 uuid 映射再落本机 ID；剥离远端 `id`。移动 `importData` 按 uuid 合并（不覆盖式清空）。`/api/sync/preview` dry-run 端点。**REAME 表格软删除过滤** | ✅ 已实施 |
| **T2** | 导入前自动备份 | 桌面/移动导入同步包前先 `backup_database()` / 本地 JSON 备份，失败可回退。桌面导入前调用 `/api/backup` | 待做 |
| **T3** | 同步预览 UX | 桌面设置页导入前展示新增/更新/跳过数量，用户确认后才写入。设置页加 `previewImport` | 待做 |
| **T4** | 智能导入发布化 | 支持负数支出 CSV；候选账单可取消（行级 checkbox）；去重检测（同日期+同金额+同备注视为重复） | 待做 |
| **T5** | EXE 重打包 | `build_exe.ps1` 重新打包，产物 `release/personal-finance/`，干净首次启动烟测 + 旧库升级烟测 | 待做 |
| **T6** | Android APK | 用户本机 `npx cap add android` + `npx cap sync android` + `npx cap build android`；本沙箱只文档化验证步骤（同八期） | 待做 |
| **T7** | 文档与截图 | `docs/user-guide.md`（安装/数据目录/备份/互通）、`docs/release-checklist.md`、`release/checksums.txt`；截图 `51-56`（导入预览/同步预览/APK 安装/移动记账/数据一致/桌面启动）| 待做 |
| **T8** | 发布回归 | pytest 全绿、`tsc -b`、`vite build`、EXE 烟测、APK 烟测（用户本机）、版本统一 `10.0.0`。README 阶段路线/复核结论/下一期方案三处更新 | 待做 |

## 5. 风险与未决项

- **APK 本沙箱不打**：同八期约束。十期满打满算产出电容配置 + 文档化命令 + 移动模拟截图 = 模拟器证明。
- **EXE 重打包**：需要 PyInstaller 全量打包（约 1-2 分钟），新包约 14MB。烟测需干净用户目录和旧库升级两种场景。
- **同步 v2 向后兼容**：`import_package` 已按 `version` 字段判断 v1/v2，v1 走旧路径。

## 6. 本会话已实施的十期前置修复

以下 README 九期复核结论中列出的 P0/P1 项已在本会话修复：

| 原问题 | 修复内容 |
|---|---|
| P1 同步包导入数字外键 | sync.py v2：导出加 `account_uuid`，导入先建 uuid 映射再写本地 ID |
| P1 同步导入带远端 id | `_merge_one` 自动剥离远端 `id`（new record 时不 set id） |
| P1 移动端覆盖式导入 | `localFinanceRepository.importData` 改为 uuid 合并（按 updated_at 比较） |
| P2 同步缺少预览 | `POST /api/sync/preview` dry-run 端点（统计不 commit） |
| P2 智能导入负数跳过 | `importers.py` _clean_amount 支持负数金额，负数→支出取绝对值 |
| P2 CSV 负数支出 | `parse_csv` 用 `_clean_amount` 替代 `_safe_float`，负数自动判支出 |
