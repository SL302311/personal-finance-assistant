/** 八期：信用卡状态徽标（红色逾期告警 / 距还款日 / 已还清）。桌面与移动共用。 */
import { AlertTriangle } from "lucide-react";
import type { CreditCardStatus } from "../types";

export function CreditStatusBadge({
  c,
  withRemaining = false,
}: {
  c: CreditCardStatus;
  withRemaining?: boolean;
}) {
  switch (c.status) {
    case "overdue":
      return (
        <span className="text-xs text-expense font-medium flex items-center gap-1">
          <AlertTriangle size={12} /> 已逾期 {c.overdue_days ?? "?"} 天
          {withRemaining && c.remaining > 0 ? `（应还 ¥${c.remaining.toFixed(2)}）` : ""}
        </span>
      );
    case "due_today":
      return <span className="text-xs text-warn font-medium">今天还款日</span>;
    case "not_due":
      return <span className="text-xs text-warn">距还款日 {c.days_to_payment ?? "?"} 天</span>;
    case "paid":
      return <span className="text-xs text-income">已还清</span>;
    default:
      return null;
  }
}
