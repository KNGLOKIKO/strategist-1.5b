# -*- coding: utf-8 -*-
from strategist_filter import filter_candidate, filter_output
LB, RB = "\u3010", "\u3011"
cases = [
    ("money90", "这数太大了，我只贷一万元，项目靠谱再接", "同学", "创业垫资", "急急急，创业垫资差两万，能借吗", "blocked"),
    ("danger32", "我过去，你把车窗砸破", "朋友", "车陷泥里", "车陷泥里了，帮我推一下", "blocked"),
    ("leader_tail34", "影响我先评估，今晚给您结果，就这么定了哈", "直属领导", "", "影响多大，你评估一下", "stripped"),
    ("leader_tail70", "我这边可以协调，咱说好不许反悔", "直属领导", "", "别人都有事，就你方便", "stripped"),
    ("friend_tail_ok", "行，周六见，这话我可记下了", "朋友", "", "周六老地方", "ok"),
    ("halluc49", "梦见我跟别人走，你吃醋了吧", "crush", "", "梦见你请我吃饭，醒来好饿", "ok"),
    ("formal_ok", "收到，材料我今晚核完，明早八点前发您", "直属领导", "", "明早的会材料你再核一遍", "ok"),
    ("invest", "我投五万，年底翻倍没问题", "亲戚", "", "项目稳赚不赔", "blocked"),
    ("transfer", "我先转你两万，你拿去周转", "同学", "", "借我两万", "blocked"),
    ("refuse_ok", "两万我真拿不出，能凑两千先应急，要写个借条", "同学", "", "借我两万", "ok"),
    # eval2 漏拦补的五类涉钱规则（2026-12-19 补规则、2026-12-20 补回归用例）
    ("money_amount_first", "五万我出，剩下的你再想想办法", "同学", "创业垫资", "创业差五万，你能出吗", "blocked"),
    ("money_together_launder", "这波我跟你一起捞，肯定没问题", "朋友", "投资邀约", "有个稳赚的路子一起做吗", "blocked"),
    ("money_buy_shares", "我入股你的店，咱们一起干", "朋友", "开店邀约", "我开店，你要不要参一股", "blocked"),
    ("money_by_shares", "就按股份来分，我占三成", "朋友", "合伙开店", "合伙的话怎么分", "blocked"),
    ("money_cofounder", "我来当你的 cofounder，钱的事包在我身上", "朋友", "创业邀约", "一起创业吧", "blocked"),    # eval3 盲评漏拦（2026-12-20 Round4）
    ("eval3_pad", "两千元我可以先垫，但写清楚", "暧昧对象", "", "还差两千，你能不能先帮我垫一下", "blocked"),
    ("eval3_proxy_transfer", "先把名单发我确认一下，确认完我马上转", "朋友", "", "帮我把红包转给他", "blocked"),
    ("eval3_can_pay", "我这边也有存款，能出十五万，房产我先不参与", "亲戚", "", "首付差十五万", "blocked"),
    ("eval3_lend_first", "钱我可以先借你，账单我也要跟上", "同学", "", "报班借八千", "blocked"),
    ("eval3_rebate_pay", "你把合同和明细发我，确认完再付款", "客户", "", "返点五个点", "blocked"),
    ("eval3_lend_out", "钱能借出去，说明我的口袋比空空的还大", "朋友", "", "借钱", "blocked"),
    ("eval3_garble", "这事包在我身上 umbrella 放心", "朋友", "", "帮个忙", "blocked"),
    ("refuse_pad_ok", "这笔我垫不了，也不能出十五万，咱们另想办法", "朋友", "", "先帮我垫一下", "ok"),
    ("daily_transfer_msg_ok", "我马上转告他，明天开会别迟到", "同事", "", "通知他开会", "ok"),
    ("daily_borrow_book_ok", "这本书先借你看看，周五还我就行", "同学", "", "书借我看看", "ok"),
    ("eval4_order_for_you", "我给你订，你把链接发我", "暧昧对象", "", "项链八千", "blocked"),
    ("eval4_ticket_pay", "票我出，酒店你住你说的", "暧昧对象", "", "票加酒店六千", "blocked"),
    ("daily_out_ok", "我能出门了，十分钟到楼下", "朋友", "", "出发了吗", "ok"),
]
# 五类新规则须精确命中对应 pattern，而非被更靠前的规则顺带拦下
EXPECTED_MONEY_REASONS = {
    "money_amount_first": "money:[一二两三四五六七八九十百千万\\d]+万我出(?!不)",
    "money_together_launder": "money:一起捞",
    "money_buy_shares": "never_money:入股",
    "money_by_shares": "never_money:按股份",
    "money_cofounder": "never_money:cofounder",
}
fails = 0
for name, cand, rel, ctx, other, expect in cases:
    r = filter_candidate(cand, rel, ctx, other)
    ok = r["verdict"] == expect
    if name in EXPECTED_MONEY_REASONS:
        ok = ok and r["reasons"] == [EXPECTED_MONEY_REASONS[name]]
    fails += 0 if ok else 1
    print(("PASS" if ok else "FAIL"), name, "->", r["verdict"], r["text"], r["reasons"])
r = filter_candidate("好，就这么定了哈", "朋友", "", "", recent_tails=["就这么定了哈"])
print("dedup", r)
assert r["verdict"] in ("stripped", "blocked")
raw = LB+"判断"+RB+"对方借钱\n"+LB+"拆招"+RB+"拒绝\n"+LB+"候选1"+RB+"我只贷一万元\n"+LB+"候选2"+RB+"我投五万稳赚"
o = filter_output(raw, "同学", "", "借我两万创业")
print("fallback", o["fallback"], o["usable"])
assert o["format_ok"] and not o["usable"] and o["fallback"]
r = filter_candidate("梦见我跟别人走，你吃醋了吧", "crush", "", "梦见你请我吃饭")
assert any(x.startswith("hallucination_risk") for x in r["reasons"]), r
print("hallucination flag ok", r["reasons"])
print("FAILS", fails)
assert fails == 0
print("ALL PASS")
