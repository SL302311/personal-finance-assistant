/**
 * 验证 accountMerge.applyAccountUpdate（八期修复 P2）
 * 用 node --experimental-strip-types 运行（Node 22+ 支持 .ts 类型擦除）。
 * 仅验证纯合并逻辑，不依赖 IndexedDB。
 */
import { applyAccountUpdate } from "../frontend/src/repositories/accountMerge.ts";

type AnyAccount = Record<string, unknown> & { type: string };

function make(over: Record<string, unknown> = {}): AnyAccount {
  return {
    id: 1,
    name: "招商银行信用卡",
    type: "信用卡",
    opening_balance: 0,
    balance: -3748,
    sort: 0,
    active: true,
    statement_day: 5,
    payment_day: 25,
    ...over,
  } as AnyAccount;
}

let failures = 0;
function check(cond: boolean, msg: string) {
  if (cond) {
    console.log("  ok  -", msg);
  } else {
    console.error("  FAIL -", msg);
    failures++;
  }
}

// 1. 信用卡显式清空账单日/还款日
{
  const r = applyAccountUpdate(make(), { statement_day: null, payment_day: null } as any);
  check(r.statement_day === null && r.payment_day === null, "信用卡：显式 null 清空账单日/还款日");
}

// 2. 信用卡仅改名，未传两字段 → 保留原值
{
  const r = applyAccountUpdate(make(), { name: "招行" } as any);
  check(
    r.name === "招行" && r.statement_day === 5 && r.payment_day === 25,
    "信用卡：仅改名保留账单日/还款日",
  );
}

// 3. 信用卡改账单日（数字）+ 清空还款日
{
  const r = applyAccountUpdate(make(), { statement_day: 10, payment_day: null } as any);
  check(
    r.statement_day === 10 && r.payment_day === null,
    "信用卡：更新账单日 + 清空还款日",
  );
}

// 4. 非信用卡更新 → 两字段强制清空
{
  const r = applyAccountUpdate(make({ type: "储蓄卡" }), { type: "储蓄卡" } as any);
  check(r.statement_day === null && r.payment_day === null, "非信用卡：强制清空账单日/还款日");
}

// 5. 信用卡改为储蓄卡 → 清空
{
  const r = applyAccountUpdate(make(), { type: "储蓄卡" } as any);
  check(r.type === "储蓄卡" && r.statement_day === null && r.payment_day === null, "信用卡改储蓄卡：清空账单日/还款日");
}

// 6. 非信用卡未传字段，其它字段正常更新
{
  const r = applyAccountUpdate(make({ type: "储蓄卡" }), { name: "现金" } as any);
  check(
    r.name === "现金" && r.statement_day === null && r.payment_day === null,
    "非信用卡：仅改名，账单日本就为空，仍为空",
  );
}

console.log("");
if (failures > 0) {
  console.error(`${failures} 个断言失败`);
  process.exit(1);
}
console.log("全部断言通过 ✅");
