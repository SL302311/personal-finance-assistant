/**
 * 根组件（八期修复 P1）
 * 只调用 useAppMode() 一个 hook 并按 mode 渲染对应壳，自身不持有任何状态。
 * 桌面壳（DesktopShell）与移动壳（MobileShell）各自维护固定的 hooks 数量，
 * 因此窗口缩放跨 768px 切换移动/桌面时不会触发 React 的 hooks 顺序错误。
 */
import { useAppMode } from "./appMode";
import MobileShell from "./pages/MobileShell";
import DesktopShell from "./pages/DesktopShell";

export default function App() {
  const mode = useAppMode();
  return mode === "mobile" ? <MobileShell /> : <DesktopShell />;
}
