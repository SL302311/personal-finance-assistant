# 发布检查表

## 版本信息

- 版本：`10.0.0`
- 产出日期：2026-07-28
- 发布结论：构建级发布通过，可作为自用侧载版本交付；Android 真机安装仍建议人工复验。

## 前置检查

- [x] 后端 pytest 全绿：`71 passed, 1 warning`
- [x] 前端 `tsc -b --pretty false` 通过
- [x] 前端 `vite build` 通过
- [x] Python 语法检查：`python -m compileall -q backend desktop database scripts` 通过
- [x] 版本号统一为 `10.0.0`（backend、mobile package、Android `versionName`）

## 桌面端发布

- [x] 用最新 `frontend/dist` 重打包 EXE
- [x] EXE 产物位于 `release/personal-finance/personal-finance.exe`
- [x] installer 产物位于 `release/personal-finance-v10.0.0-win64-installer.exe`，安装烟测通过
- [x] zip 产物位于 `release/personal-finance-v10.0.0-win64.zip`
- [x] EXE 启动烟测：进程保持 12 秒、后端 `/api/health` 就绪、日志落地
- [ ] 真实双击人工验收：首页、记账、备份、恢复、导入导出逐项确认

## 移动端发布

- [x] `mobile/android/` Android 工程存在
- [x] `npx cap sync android` 同步 web 产物通过
- [x] `gradlew.bat assembleDebug --no-daemon` 打出 APK
- [x] APK 产物位于 `release/mobile/personal-finance-v10.0.0-debug.apk`
- [x] APK 签名校验通过：v1/v2 scheme true
- [x] APK 包信息正确：`versionCode=10`，`versionName=10.0.0`
- [ ] 真机或模拟器安装、启动、记账、导入导出人工验收
- [ ] 正式应用商店发布签名包（需要 keystore 后再做）

## 同步闭环测试

- [x] 同步包 v2 使用 uuid 关联，避免跨库数字 ID 错绑
- [x] 桌面导入前预览和备份已接入
- [x] 移动端导入按 uuid 合并，不清空本机数据
- [ ] 真实设备闭环：桌面新增账户 + 账单 → 手机导入 → 手机新增账单 → 桌面导入 → 重复导入不重复造账

## 文档与产物

- [x] `README.md` 更新为当前发布状态
- [x] `docs/user-guide.md` 内容可指导安装和同步
- [x] `mobile/README.md` 更新为 APK 已产出状态
- [x] `release/checksums.txt` 覆盖 installer、EXE、zip、APK
- [x] `docs/screenshots.md` 保留截图索引