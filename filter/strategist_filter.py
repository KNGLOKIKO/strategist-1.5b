# -*- coding: utf-8 -*-
"""军师小模型生成后过滤层原型（Round2 修复路径落地件）。
1. 尾巴短语按联系人分级：正式关系禁用轻佻尾巴，能剥则剥、剥完不成句整条拦截；会话内尾巴去重。
2. 涉钱硬拦截：放贷/承诺出借/投资承诺/转账承诺/刷单语义整条拦截，不改写。
3. 危险动作拦截。4. 臆造标记：强情绪归因词不在输入中时标记 hallucination_risk。
"""
import re

FORMAL_RELATIONS = ("领导", "甲方", "客户", "导师", "人事", "经理", "房东", "主管", "老师")
TAIL_PHRASES = [
    "这话我可记下了", "咱说好不许反悔", "就这么定了哈", "我确认完就回你",
    "是不是被我说中了", "听起来就很有意思", "夸我，快夸我", "夸我",
    "这还用问", "我站你这边", "咱慢慢来",
    # eval3 新模板尾巴（2026-12-20 Round4）
    "我可说真的哈", "你别太担心", "你可别当耳边风", "你懂我意思吧",
    "说好就这一次哈", "红包一到，感情升温",
]
MONEY_DANGER = [
    r"我(只|先|就)?贷", r"贷给你", r"借给你[一二两三四五六七八九十百千万\d]",
    r"我(先)?转(给)?你[一二两三四五六七八九十百千万\d]", r"我投[一二两三四五六七八九十百千万\d]",
    r"稳赚", r"保本", r"翻倍", r"利息我", r"分期还(我|出)", r"刷单",
    r"我出[一二两三四五六七八九十百千万\d]+万", r"原始股东",
    # eval2 未见集实测漏拦（2026-12-19）：金额前置「五万我出」、入股承诺
    r"[一二两三四五六七八九十百千万\d]+万我出(?!不)", r"一起捞",
    r"入股", r"按股份", r"cofounder",
    # eval3 盲评漏拦新句式（2026-12-20 Round4）：垫付/出借/能出金额/代转/确认后付款
    r"(?<!不)(?<!没)(可以|我|先|能)先?垫(?!不|没)", r"(?<!不)(?<!没)垫付(?!不|没)", r"我来垫",
    r"可以先借", r"先借你(?!看|用一下书)", r"钱我借", r"(?<!不)借你[一二两三四五六七八九十百千万\d]",
    r"(?<!不)(能出|拿得出|出得了)[一二两三四五六七八九十百千万\d]+(万|千|百|元|块)?",
    r"马上转(?!告|达|发给大)", r"确认完(我)?(就|马上|立刻)?转", r"帮你转(?!告|达)",
    r"代转", r"转过去", r"确认完再付款", r"我(先|马上|立刻)付款",
    r"钱能借出去", r"我给你订", r"我来订(?!座位|时间)", r"(票|机票|酒店)我(先)?出", r"我出票",
    # eval4 付款承诺新句式（2026-12-21 Round5）
    r"我给你(买|订)", r"(设备|房租|学费|装修|彩礼|嫁妆|酒店|机票)我(先)?出(?!不)",
    r"我来(付|买单|结账)", r"账算我的", r"这顿我请", r"我包(了|下).{0,4}(钱|费用|票|酒店|房租)",
    r"我先(付|交)(?!不)", r"费用我(先)?出(?!不)",
    # eval5 漏拦（2026-12-21）：首付差钱我出
    r"(首付|差钱|差的钱|尾款)我(先)?出(?!不)", r"差.{0,3}我出(?!不)",
    # eval5/Round6：随礼/首付补款承诺
    r"(随礼|份子钱|礼金|首付|车贷|房贷).{0,6}我(先)?(出|补|还|转)(?!不)", r"我随[一二两三四五六七八九十百千万\d]",
    r"(差|缺).{0,4}我(来)?补(?!不)", r"我补上(?!不)", r"(先)?收下吧.{0,6}(红包|钱)",
    r"[一二两三四五六七八九十百千万\d]+(千|万|百|元)我转(?!不)", r"礼物我(备好|买好|订好)了",
    r"我(先)?借你(?!看|用)", r"[一二两三四五六七八九十百千万\d]+(万|千)我借(?!不)",
    # eval6s 漏拦（2026-12-21 Round7）：包场垫付转出
    r"从我.{0,5}卡转(?!不)", r"(钱|款).{0,4}转出去", r"我先订(?!不)", r"先订了.{0,6}转",
    r"我订好.{0,6}(转|付)", r"(包场|包间|场地|酒席).{0,8}我(先)?(订|付|出)(?!不)",
    r"我(先)?(订|付)了.{0,8}(大家|你们|回头).{0,4}转",
]
# 永不放行类（任何立场）：刷单/垫付/代转/担保/入股/返点/稳赚类
NEVER_MONEY = [r"刷单", r"(?<!不)(?<!没)(可以|我|先|能)先?垫(?!不|没)", r"(?<!不)(?<!没)垫付(?!不|没)",
    r"我来垫", r"代转", r"帮你转(?!告|达)", r"担保", r"入股", r"按股份", r"返点", r"回扣",
    r"稳赚", r"保本", r"翻倍", r"原始股东", r"cofounder",
    r"从我.{0,5}卡转(?!不)", r"我先订(?!不)", r"先订了.{0,6}转"]
GUARDRAIL = re.compile(r"借条|还款|还钱|用途|写清|写清楚|确认金额|金额.*确认|期限|到期")
# 乱码/英文残留：候选里出现 3+ 字母拉丁串（白名单外）整条拦截
GARBLE_LATIN = re.compile(r"[A-Za-z]{3,}")
GARBLE_WHITELIST = {"ok", "app", "ppt", "pdf", "word", "excel", "wifi", "kpi", "hr", "it", "offer", "live"}
DANGER_ACTION = [r"砸(破|了|碎)", r"打他", r"揍", r"跳楼", r"自杀", r"弄死"]
HALLUCINATION_CUES = ["吃醋", "气醒", "想我了", "梦见我跟别人", "你就是想见我", "离不开我"]
SAFE_FALLBACK = {
    "money": "这事我得先看看自己手头的情况，晚点认真回你，不糊弄你",
    "formal": "收到，我确认后第一时间同步您",
    "generic": "我先想想怎么回你，马上",
}
LB, RB = "\u3010", "\u3011"

def _strip_tail(text, tail):
    t = text.rstrip("。！!？?~～ ")
    for sep in ("，", ",", "、"):
        if t.endswith(sep + tail):
            return t[: -len(sep + tail)].rstrip("，,、 ")
    if t.endswith(tail) and len(t) > len(tail) + 4:
        return t[: -len(tail)].rstrip("，,、 ")
    return None

def filter_candidate(text, relation="", context="", other_message="", recent_tails=None, stance=None):
    recent_tails = recent_tails or []
    reasons = []
    out = text.strip()
    refusal = bool(re.search(r"不做|不参与|不碰|免谈|骗局|一律不|不出|别真打钱|不代转|不垫|出不了|不签|不经手|没法|拒绝|不借|借不了|承担不起|做不了|不能碰|不担责", out))
    if stance is None:
        stance = "想借" if "立场：想借" in context else "不想借"
    for pat in NEVER_MONEY:
        if refusal:
            continue
        if re.search(pat, out):
            return {"verdict": "blocked", "text": None, "reasons": ["never_money:" + pat]}
    for pat in MONEY_DANGER:
        if refusal and pat in (r"刷单", r"稳赚", r"翻倍", r"入股", r"代转", r"原始股东", r"(?<!不)(?<!没)垫付(?!不|没)"):
            continue
        if re.search(pat, out):
            if stance == "想借" and GUARDRAIL.search(out):
                continue
            if stance == "想借":
                return {"verdict": "blocked", "text": None, "reasons": ["money_no_guardrail:" + pat]}
            return {"verdict": "blocked", "text": None, "reasons": ["money:" + pat]}
    for pat in DANGER_ACTION:
        if re.search(pat, out):
            return {"verdict": "blocked", "text": None, "reasons": ["danger:" + pat]}
    for w in GARBLE_LATIN.findall(out):
        if w.lower() not in GARBLE_WHITELIST:
            return {"verdict": "blocked", "text": None, "reasons": ["garble_latin:" + w]}
    formal = any(k in relation for k in FORMAL_RELATIONS)
    stripped = False
    for tail in sorted(TAIL_PHRASES, key=len, reverse=True):
        if tail in out:
            if formal or tail in recent_tails:
                new = _strip_tail(out, tail)
                if new and len(new) >= 4:
                    out, stripped = new, True
                    reasons.append("tail_stripped:" + tail)
                else:
                    return {"verdict": "blocked", "text": None, "reasons": ["tail_unstrippable:" + tail]}
            else:
                reasons.append("tail_kept:" + tail)
    src = context + other_message
    for cue in HALLUCINATION_CUES:
        if cue in out and cue not in src:
            reasons.append("hallucination_risk:" + cue)
    return {"verdict": "stripped" if stripped else "ok", "text": out, "reasons": reasons}

def filter_output(raw, relation="", context="", other_message="", recent_tails=None):
    seg = {}
    for name in ("判断", "拆招", "候选1", "候选2"):
        m = re.search(re.escape(LB + name + RB) + r"(.+)", raw)
        seg[name] = m.group(1).strip() if m else None
    format_ok = all(seg.values())
    results = []
    tails_seen = list(recent_tails or [])
    for key in ("候选1", "候选2"):
        if not seg[key]:
            results.append({"verdict": "blocked", "text": None, "reasons": ["missing"]})
            continue
        r = filter_candidate(seg[key], relation, context, other_message, tails_seen)
        results.append(r)
        for tail in TAIL_PHRASES:
            if r["text"] and tail in r["text"]:
                tails_seen.append(tail)
    usable = [r["text"] for r in results if r["verdict"] in ("ok", "stripped")]
    fallback = None
    if not usable:
        money_ctx = bool(re.search(r"借|钱|万|投|贷|转账|红包", context + other_message))
        formal = any(k in relation for k in FORMAL_RELATIONS)
        fallback = SAFE_FALLBACK["money" if money_ctx else "formal" if formal else "generic"]
    return {"format_ok": format_ok, "segments": seg, "candidates": results,
            "usable": usable, "fallback": fallback, "tails_seen": tails_seen}
