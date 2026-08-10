/** 轻量 Toast 提示（六期：lucide 图标 + 设计 token） */
import { createContext, useCallback, useContext, useRef, useState } from "react";
import { CheckCircle2, CircleAlert, Info } from "lucide-react";

interface ToastMsg {
  id: number;
  text: string;
  kind: "success" | "error" | "info";
}

const ToastContext = createContext<(text: string, kind?: "success" | "error" | "info") => void>(
  () => {}
);

export const useToast = () => useContext(ToastContext);

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [msgs, setMsgs] = useState<ToastMsg[]>([]);
  const seq = useRef(0);

  const push = useCallback((text: string, kind: "success" | "error" | "info" = "success") => {
    const id = ++seq.current;
    setMsgs((m) => [...m, { id, text, kind }]);
    setTimeout(() => setMsgs((m) => m.filter((x) => x.id !== id)), 2600);
  }, []);

  return (
    <ToastContext.Provider value={push}>
      {children}
      <div className="fixed top-16 left-1/2 -translate-x-1/2 z-50 space-y-2 pointer-events-none">
        {msgs.map((m) => (
          <div
            key={m.id}
            className={`flex items-center gap-2 px-4 py-2.5 rounded-lg shadow-lg text-sm font-medium text-white ${
              m.kind === "success" ? "bg-income" : m.kind === "error" ? "bg-expense" : "bg-brand"
            }`}
          >
            {m.kind === "success" ? (
              <CheckCircle2 size={16} />
            ) : m.kind === "error" ? (
              <CircleAlert size={16} />
            ) : (
              <Info size={16} />
            )}
            {m.text}
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}
