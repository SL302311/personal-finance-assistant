/** 账户类型图标（六期：lucide 线性图标替代 emoji） */
import { Banknote, CreditCard, Landmark, MessageCircle, Smartphone, Wallet } from "lucide-react";
import type { AccountType } from "../types";

const MAP: Record<AccountType, typeof Wallet> = {
  现金: Banknote,
  储蓄卡: Landmark,
  信用卡: CreditCard,
  支付宝: Smartphone,
  微信: MessageCircle,
  其他: Wallet,
};

export function AccountIcon({
  type,
  size = 15,
  className = "",
}: {
  type: AccountType;
  size?: number;
  className?: string;
}) {
  const Icon = MAP[type] ?? Wallet;
  return <Icon size={size} className={className} aria-label={type} />;
}
