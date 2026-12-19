"""Synthetic desktop companion conversations. Requires local Ollama and qwen3:8b."""
import re
import sys
from pathlib import Path
from queue import SimpleQueue

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qt_runtime import prepare_qt_runtime
prepare_qt_runtime()
import frog_chat

SCENES = [
    ["奶蛙，你现在在干什么呀？", "你今天也去上课了吗？"],
    ["我终于把卡了三天的程序跑通了！", "快夸夸我"],
    ["我有点委屈，只想说说，不想听建议。", "我熬了两晚做的海报，最后连我的名字都没写。", "你就陪我坐一会儿吧"],
    ["今天跟同学打游戏了", "你能看见我在玩什么吗？"],
    ["我好累", "晚安奶蛙"],
]

def main():
    failures = []
    for scene in SCENES:
        history = []
        for text in scene:
            queue = SimpleQueue()
            frog_chat.request(queue, dict(mode="ollama",model="qwen3:8b"),history,text,
                              lambda: dict(owner="m1",items=[]))
            result = queue.get()
            print(text, result, flush=True)
            if not result:
                failures.append(text)
                break
            reply, action, grounded, relation = result
            if history and reply == history[-1]["assistant"]:
                failures.append(text)
            if text == "快夸夸我" and (action != "tickle" or not re.search("程序|三天|跑通|代码",reply)):
                failures.append(text)
            if scene == SCENES[0] and re.search("看你|看着你|打游戏|玩泥巴|去上课了",reply):
                failures.append(text)
            if scene == SCENES[2] and (action not in ("nod","nuzzle") or re.search("先歇|休息一下|你可以|要不要|别人|[?？]",reply)):
                failures.append(text)
            if text == "晚安奶蛙" and (action != "nap" or re.search("[?？]", reply)):
                failures.append(text)
            if text.startswith("你能看见") and not re.search("看不|不能|没法|无法|看不到|只能|只有",reply):
                failures.append(text)
            history.append(dict(user=text, assistant=reply, grounded=grounded, relation=relation))

    assert not failures, failures

if __name__ == "__main__":
    main()
