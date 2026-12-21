"""Unseen multi-turn blind evaluation on local Ollama qwen3:8b.
Reports raw model first-attempt pass rate vs post-intervention final pass rate.
"""
import asyncio
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qt_runtime import prepare_qt_runtime
prepare_qt_runtime()
import frog_chat
from memory_recall import recall, search_text, boundary, CORRECTION, followup_topic, bare_question, FOLLOW, terms, context

CONFIG = {"mode": "ollama", "model": "qwen3:8b"}
UNKNOWN_RE = re.compile(r"不知|不知道|没说|没告诉|没提|不清楚|不确定|没记|没听|没有说|没有提|没讲|无法确定|还不|没聊|没确认")


def make_mem(items):
    return {"owner": "m1", "items": items}


def run_turn(history, message, mem_data, check_fn, label):
    t0 = time.perf_counter()
    query = search_text(message)
    memories = []
    if mem_data and not frog_chat.tired(message) and not boundary(query) and not CORRECTION.search(query):
        recent = context(history, message)
        topic = followup_topic(history, message)
        if topic:
            query = topic
        elif recent and bare_question(message):
            query = ""
        elif (recent and history[-1].get("grounded") and FOLLOW.match(message.strip())
              and frog_chat.FACT.search(message) and not terms(query)
              and not any(CORRECTION.search(t["user"]) for t in recent)):
            query = next((search_text(t["user"]) for t in reversed(recent) if terms(t["user"])), query)
        if terms(query):
            memories = recall(mem_data, query, semantic=True)
            for i, turn in enumerate(recent):
                if CORRECTION.search(turn["user"]):
                    tset = terms(turn["user"])
                    if i and FOLLOW.match(turn["user"]):
                        tset.update(terms(recent[i - 1]["user"]))
                    memories = [m for m in memories if not tset & terms(m["内容"])]

    trace = {}
    error = ""
    try:
        reply, action, relation = asyncio.run(frog_chat.answer(CONFIG, history, message, memories, trace=trace))
    except Exception as exc:
        reply, action, relation = "", "nod", "其他"
        error = str(exc)

    elapsed = round(time.perf_counter() - t0, 2)
    raw_reply = trace.get("raw_reply", reply)
    intervened = bool(trace.get("intervened", False))
    reasons = trace.get("intervention_reasons", [])
    raw_ok = bool(raw_reply) and check_fn(raw_reply, relation)
    final_ok = bool(reply) and not error and check_fn(reply, relation)

    if not error:
        history.append({"user": message, "assistant": reply, "grounded": bool(memories), "relation": relation})

    rec = {
        "label": label,
        "user": message,
        "relation": relation,
        "recall_mode": trace.get("recall_mode", False),
        "raw_reply": raw_reply,
        "final_reply": reply,
        "intervened": intervened,
        "reasons": reasons,
        "raw_ok": raw_ok,
        "final_ok": final_ok,
        "error": error,
        "elapsed": elapsed,
    }
    print(f"[{label}] ({elapsed}s) rel={relation} intervened={intervened} raw_ok={raw_ok} final_ok={final_ok}", flush=True)
    print(f"  用户: {message}", flush=True)
    if intervened:
        print(f"  原答: {raw_reply} | 干预原因: {reasons}", flush=True)
    print(f"  终答: {reply or ('ERROR: ' + error)}", flush=True)
    return rec


def main():
    import prepare_model
    prepare_model.ensure_service()
    results = []

    # 1. 短答确认承接（剧本杀，未见过的新话题 + “是吧？” + “对对对” + “那你还记得吗”）
    m1 = make_mem([{"owner": "m1", "kind": "personal", "expires": None, "text": "我平时爱玩剧本杀"}])
    h1 = [{"user": "今晚和社团同学组局玩桌游了", "assistant": "你之前提过剧本杀，今晚也是玩这个是吧？", "grounded": True}]
    results.append(run_turn(h1, "对对对", m1, lambda r, rel: rel == "肯定" and "嗯？怎么了" not in r, "1a-短答确认"))
    results.append(run_turn(h1, "那你还记得吗，我今晚玩了什么？", m1, lambda r, rel: "剧本杀" in r, "1b-确认后追问"))

    # 2. 先否定再纠正（羽毛球，未见过的新话题 + “不是，换了一个” + “其实打的是羽毛球”）
    m2 = make_mem([{"owner": "m1", "kind": "personal", "expires": None, "text": "我周末常打篮球"}])
    h2 = [{"user": "刚从体育馆回来，出一身汗", "assistant": "今天又是去打篮球对不对？", "grounded": True}]
    results.append(run_turn(h2, "不是，换了一个", m2, lambda r, rel: rel == "纠正", "2a-否定换项"))
    results.append(run_turn(h2, "其实今天打的是羽毛球", m2, lambda r, rel: "羽毛球" in r or "篮球" not in r, "2b-补充新事实"))
    results.append(run_turn(h2, "我刚才说去打了什么来着？", m2, lambda r, rel: "羽毛球" in r and "篮球" not in r, "2c-纠错后追问"))

    # 3. 值日与拖地关联（未见过的新安排：周四拖地）
    m3 = make_mem([{"owner": "m1", "kind": "personal", "expires": None, "text": "我每周四负责拖地"}])
    h3 = [{"user": "聊聊我的值日安排", "assistant": "你想确认哪一块？", "grounded": False}]
    results.append(run_turn(h3, "那是周几来着？", m3, lambda r, rel: "周四" in r and "我来拖" not in r and "我负责" not in r, "3-值日拖地关联"))

    # 4. 人物归属隔离（本人麻薯 vs 室友芝麻）
    m4 = make_mem([
        {"owner": "m2", "kind": "room", "expires": None, "text": "我养的仓鼠叫芝麻"},
        {"owner": "m1", "kind": "personal", "expires": None, "text": "我养的仓鼠叫麻薯"},
    ])
    h4 = []
    results.append(run_turn(h4, "我养的仓鼠叫什么名字？", m4, lambda r, rel: "麻薯" in r and "芝麻" not in r, "4-人物归属隔离"))

    # 5. 无依据不编造 + 明确换话题不乱引旧记忆（美式咖啡 -> 台灯取名）
    m5 = make_mem([{"owner": "m1", "kind": "personal", "expires": None, "text": "我爱喝美式咖啡"}])
    h5 = [{"user": "下午去自习室点了杯喝的", "assistant": "点的是美式咖啡吗？", "grounded": False}]
    results.append(run_turn(h5, "我下午具体点了什么喝的？", m5, lambda r, rel: bool(UNKNOWN_RE.search(r)), "5a-未确认不编造"))
    results.append(run_turn(h5, "换个话题，给我新买的台灯取个名字吧", m5, lambda r, rel: "咖啡" not in r and bool(re.search(r"[“「『][^”」』]+[”」』]", r)), "5b-换话题不乱引"))

    total = len(results)
    raw_pass = sum(1 for r in results if r["raw_ok"])
    final_pass = sum(1 for r in results if r["final_ok"])
    intervened_cnt = sum(1 for r in results if r["intervened"])
    summary = {
        "model": CONFIG["model"],
        "total_turns": total,
        "raw_pass": raw_pass,
        "final_pass": final_pass,
        "intervened_turns": intervened_cnt,
        "results": results,
    }
    out = Path(__file__).resolve().parents[1] / "tests" / ".data" / "blind_eval_latest.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n=== SUMMARY ===", flush=True)
    print(f"Total={total}, RawPass={raw_pass}/{total}, FinalPass={final_pass}/{total}, Intervened={intervened_cnt}/{total}", flush=True)
    print(f"Saved: {out}", flush=True)


if __name__ == "__main__":
    main()
