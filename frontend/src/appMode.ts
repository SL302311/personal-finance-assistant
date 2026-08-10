/**
 * 运行模式判定（八期）
 * - Capacitor 原生平台（android/ios）→ mobile
 * - 否则 URL 带 ?mode=mobile 或 视口宽度 ≤ 768px → mobile
 * - 默认 desktop
 *
 * 仅在 Capacitor 平台或显式 ?mode=mobile 时锁定 mobile；
 * 纯视口判定会随窗口缩放动态切换，便于桌面开发时预览移动布局。
 */
import { useEffect, useState } from "react";

export type AppMode = "desktop" | "mobile";

declare global {
  interface Window {
    Capacitor?: {
      isNativePlatform?: () => boolean;
      getPlatform?: () => string;
    };
  }
}

function detectMode(): AppMode {
  const cap = window.Capacitor;
  if (cap) {
    if (cap.isNativePlatform?.()) return "mobile";
    if (["android", "ios"].includes(cap.getPlatform?.() ?? "")) return "mobile";
  }
  const params = new URLSearchParams(window.location.search);
  if (params.get("mode") === "mobile") return "mobile";
  if (window.innerWidth <= 768) return "mobile";
  return "desktop";
}

let cached: AppMode | null = null;

export function getAppMode(): AppMode {
  if (cached === null) cached = detectMode();
  return cached;
}

export function useAppMode(): AppMode {
  const [mode, setMode] = useState<AppMode>(getAppMode());
  useEffect(() => {
    const onResize = () => {
      const cap = window.Capacitor;
      const params = new URLSearchParams(window.location.search);
      // 原生平台或显式参数锁定的模式不随窗口变化
      if (cap?.isNativePlatform?.() || params.get("mode") === "mobile") return;
      setMode(window.innerWidth <= 768 ? "mobile" : "desktop");
    };
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);
  return mode;
}
