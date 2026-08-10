/**
 * Capacitor 配置（十期：改用 .js 避免 CLI 解析 .ts 失败）
 */
const config = {
  appId: "com.personalfinance.app",
  appName: "个人记账助手",
  webDir: "../frontend/dist",
  server: {
    androidScheme: "https",
  },
};

module.exports = config;
