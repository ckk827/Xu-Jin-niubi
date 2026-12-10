"""Real Qwen generation for topics outside the three seeded examples, without saving a covenant."""
import asyncio
import json
import os
from pathlib import Path
import sys
import uuid
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    os.environ["SOULBAND_CACHE_CONFIG"] = str(ROOT / "tests/.data" / ("adaptability-" + uuid.uuid4().hex) / "cache.json")
    import storage as db
    import engine
    state = db.seed()
    state.update(mode="ollama", model="qwen2.5:7b")
    state["demands"] = [
        {"id":"visitors", "member_id":"m1", "text":"带访客来寝室前先征得大家同意，访客最晚18:00离开。"},
        {"id":"borrowing", "member_id":"m2", "text":"借用个人物品须先征得物主同意，用后及时归还原处。"},
        {"id":"air", "member_id":"m3", "text":"空调温度由寝室成员一起商量，调整前先询问其他人。"}]
    proposal = asyncio.run(engine.generate(state))
    assert all(c.kind == "general" for c in proposal.clauses), proposal
    assert {s for c in proposal.clauses for s in c.sources} == {"visitors", "borrowing", "air"}
    assert not proposal.conflicts, proposal.conflicts
    report = {"real_ollama":True,"model":state["model"],"checks":["custom_topic_sources_covered","time_in_visitor_rule_not_misclassified_as_quiet","no_forced_quiet_time_conflict"],"count":3,"proposal":proposal.model_dump(),"scope":"one developer-authored example; not independent broad-quality evaluation"}
    target = ROOT / "screenshots/messages/real-custom-covenant.json";target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__ == "__main__": main()
