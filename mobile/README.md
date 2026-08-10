# 移动端（Capacitor / Android）构建说明

本目录是「个人记账助手」移动端的 Capacitor 工程。Android 原生工程位于 `android/`，当前十期发布收口已成功构建 debug 签名 APK：

```text
release/mobile/personal-finance-v10.0.0-debug.apk
```

包信息：`com.personalfinance.app`，`versionCode=10`，`versionName=10.0.0`。该 APK 可侧载安装；正式应用商店发布仍需配置 keystore 并构建 release 签名包。

## 运行模式如何判定

前端 `src/appMode.ts` 按以下优先级决定桌面 / 移动壳：

1. Capacitor 原生平台（android/ios）→ **移动**
2. URL 带 `?mode=mobile` → **移动**（开发 / 移动模拟预览用）
3. 视口宽度 ≤ 768px → **移动**
4. 其余 → **桌面**

移动模式数据走 `src/repositories/localFinanceRepository.ts`（IndexedDB，离线可用）。

## 本地预览移动原型

```bash
cd frontend
npm install
npm run dev
# 浏览器打开 http://localhost:5173/?mode=mobile
```

## 构建 Android APK

本轮实测环境：Android SDK 位于 `C:\tmp\android-sdk-20260728`，Java 为 Eclipse Adoptium JDK 21，Gradle wrapper 使用 Gradle 8.2.1。

```bash
# 1) 构建前端静态产物
cd frontend
npm install
npm run build

# 2) 同步前端产物到原生工程
cd ../mobile
npm install
npx cap sync android

# 3) 构建 APK
cd android
# Windows PowerShell 示例：
#   $env:ANDROID_HOME="C:\Users\<用户名>\AppData\Local\Android\Sdk"
#   $env:JAVA_HOME="C:\Program Files\Eclipse Adoptium\jdk-21.0.11.10-hotspot"
#   ./gradlew assembleDebug --no-daemon

# APK 输出：android/app/build/outputs/apk/debug/app-debug.apk
```

## APK 验证

本轮已执行：

```bash
apksigner verify --verbose personal-finance-v10.0.0-debug.apk
# v1/v2 scheme: true

aapt dump badging personal-finance-v10.0.0-debug.apk
# package: name='com.personalfinance.app' versionCode='10' versionName='10.0.0'
```

## 数据互通

- 移动端使用 IndexedDB 本地存储，数据不随 APK 更新丢失。
- 设置页「导出」生成 `finance-sync-YYYY-MM-DD.json`（Sync Package v2）。
- 设置页「导入」按 uuid 安全合并，不清空本机数据。
- 字段结构见 `src/repositories/financeRepository.ts` 的 `BackupData`。

## 已知边界

- 当前 APK 是 debug 签名侧载包，不是应用商店 release 签名包。
- 未接入云同步 / 登录；数据仅存本机，通过 JSON 同步包手动互通。
- 移动端信用卡还款状态为基础近似，权威数字以桌面端为准。