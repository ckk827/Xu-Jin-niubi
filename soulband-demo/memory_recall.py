"""Local recall. Never send chat text to the room host to search memories."""
import re
import httpx
import cache_settings
import time
import unicodedata

# Split at common conversational fillers so they can't create artificial matches.
FILLER = re.compile(
    r"今天|明天|后天|昨天|今晚|明晚|早上|晚上|下午|上午|最近|现在|刚才|之前|以后|每天|"
    r"什么|怎么|为什么|时候|事情|这个|那个|一下|知道|觉得|记得|记住|喜欢|想要|"
    r"我们|你们|大家|自己|奶蛙|宿舍|寝室|真的|一直|可以|有没有|有点|一点|非常|"
    r"开心|难过|伤心|紧张|焦虑|晚安|你好|早安|[我的你他她它是在有也了要很吗呀呢啊吧和与想好]"
)
RESET = re.compile(r"瞎编|别编|乱编|胡编|我没说过|重复|复读|别再说|不要再说|别提|不要提|别再提|不想聊|换个话题|换个话头|聊点别的|别老说")
MOOD = re.compile(r"(?:奶蛙)?(?:我|今天|现在|真的|特别|好|很|有点|太|非常|觉得|突然|一点也)*(?:不开心|伤心|难过|难受|焦虑|烦躁|烦|累|孤独|失落|开心|想哭|紧张|郁闷|委屈)[呀啊了啦哦]*")
FOLLOW = re.compile(r"^(?:那[，, ]*)?(?:它|这件事|这事|这个呢|现在叫|叫什么|你记错|改名|刚刚说|后来呢|再具体|接着说|继续|然后呢|还有呢|为什么呢|具体点|怎么办|再说说|怎么准备|该怎么办|我该怎么办|该怎么做|你觉得呢)")


def boundary(message):
    return bool(RESET.search(message) or MOOD.fullmatch(re.sub(r"[\W_]", "", message)))



# Topic cues supplement literal matches. Bare conversational phrases carry no topic.
GAME_QUESTION = re.compile(r"玩(?:的|了|过|的是)?(?:什么|啥|哪)|哪(?:款|个)游戏|玩的游戏叫")
TOPICS = {
    "游戏": r"游戏|开黑|打排位|玩的是|玩什么|玩啥|玩哪|玩的什么|玩了什么|玩过什么|玩(?:了|的是)?《|(?:常玩|爱玩|喜欢玩|在玩|一起玩|玩了)(?!玩具|水|雪|滑板|一天|一会|多久|几个小时)[a-zA-Z\u4e00-\u9fff]{2,}",

    "饮食": r"吃什么|吃点|口味|忌口|喜欢吃|喜欢什么菜|过敏|早餐|午餐|晚餐|早饭|午饭|晚饭|夜宵|点餐|点外卖|辣椒|怕辣|吃辣|吃素|不吃|爱吃|推荐.{0,4}菜",
    "音乐": r"音乐|听歌|歌手|听谁唱|的歌|歌曲|歌单",
    "盆栽": r"盆栽|绿植|盆花|植物",
    "猫": r"猫咪|小猫|家猫|养的猫|的猫|猫叫|猫粮|猫猫",
    "狗": r"狗狗|小狗|家狗|养的狗|的狗|狗叫|狗粮",
    "考试": r"考试|测验|期[中末]考|备考|应考",
    "值日": r"值日|值班|轮值|打扫|大扫除|搞卫生|扫地(?!机器人)|拖地|清扫|卫生(?:任务|安排|轮班|分工)|(?:地上|地板|地面).{0,7}(?:脏|灰|碎屑|头发)|倒垃圾|清理垃圾",
}
SWITCH = re.compile(r"^(?:我们)?(?:换个话题|换个话头|聊点别的)[，,。！!：:\s]+(.+)$")
LISTEN = re.compile(r"不(?:想要|需要|用|要).{0,5}(?:建议|办法|分析|道理)|别.{0,4}(?:建议|分析|讲道理)|只想.{0,5}(?:倾诉|吐槽|说说)|听我说")
CORRECTION = re.compile(r"记错|改名|改叫|改成|改到|说错|不是[^，,。？?]{1,16}[，,]?(?:而?是|叫)")
GENERIC = {"名字","叫啥","叫什","叫做","什么","记错","来着","推荐","帮忙","告诉","一下","一下子","提醒","准备","明白","好像","需要","改名","时间","哪天","记得","说说"}


def search_text(message):
    switch = SWITCH.fullmatch(message.strip())
    return switch[1] if switch else message


def terms(text):
    text = unicodedata.normalize("NFKC", text).lower()
    text = re.sub(r"测验|期末考(?:试)?|期中考(?:试)?", "考试", text)
    text = re.sub(r"打扫卫生|搞卫生|大扫除", "打扫", text)
    text = re.sub(r"轮值|值班", "值日", text)
    words = {"#"+key for key, pattern in TOPICS.items() if re.search(pattern, text)}
    if GAME_QUESTION.search(text):
        words.add("#游戏")
    text = re.sub(r"叫什么(?:名字)?|叫啥|名字|改名叫", " ", text)
    for part in FILLER.split(text):
        for word in re.findall(r"[a-z][a-z0-9]+|[\u4e00-\u9fff]{2,}", part):
            if word.isascii():
                words.add(word)
            else:
                words.update(word[i:i+2] for i in range(len(word)-1))
    return words - GENERIC


EMBED_MODEL = "qwen3-embedding:0.6b"


def similarities(message, texts):
    """Local batch only. Do not persist text or vectors across identity changes."""
    base = cache_settings.model_base_url()
    if base not in {"http://127.0.0.1:11435", "http://127.0.0.1:11434"}:
        return []
    try:
        response = httpx.post(base + "/api/embed", trust_env=False, timeout=6,
                              json={"model": EMBED_MODEL, "input": [message, *texts],
                                    "options": {"num_gpu": 0}})
        response.raise_for_status()
        query, *rows = response.json()["embeddings"]
        if not query or len(rows) != len(texts):
            return []
        return [sum(a*b for a,b in zip(query, row, strict=True)) for row in rows]
    except (httpx.HTTPError, ValueError, TypeError, KeyError):
        return []


def recall(data, message, *, semantic=False):
    message = search_text(message)
    if boundary(message) or CORRECTION.search(message):
        return []
    query = terms(message)
    if not query:
        return []
    now = time.time()
    ranked = []
    candidates = []
    topics = {w for w in query if w.startswith("#")}
    for row in data["items"]:
        if row["expires"] and row["expires"] <= now:
            continue
        if row["owner"] != data["owner"] and (row["kind"] != "room" or "#游戏" in topics or re.search(r"我(?!们)", message)):
            continue
        keys = terms(row["text"])
        matched = query & keys
        if topics and not matched.intersection(topics) and any(w.startswith("#") for w in keys):
            continue
        if semantic and row["owner"] == data["owner"]:
            candidates.append(row)
        if matched:
            score = sum(3 if w.startswith("#") else 2 for w in matched)
            ranked.append((score, row))
    # Prefer explicit evidence. Only expand a miss or break a broad topic tie.
    if semantic and candidates and (not ranked or len(ranked) > 1) and len(message) >= 4:
        pool = ([row for _, row in ranked if row["owner"] == data["owner"]]
                if ranked else candidates)[:32]
        scores = similarities(message, [row["text"] for row in pool]) if pool else []
        if scores:
            if ranked:
                weights = {id(row): score for row, score in zip(pool, scores)}
                ranked.sort(key=lambda pair: -weights.get(id(pair[1]), 0))
            else:
                order = sorted(range(len(scores)), key=scores.__getitem__, reverse=True)
                best = scores[order[0]]
                if best >= .63 and (len(order) == 1 or best - scores[order[1]] >= .05):
                    ranked.append((1, pool[order[0]]))
    # Stable order keeps the newest entry first for equally strong matches.
    result = []
    seen = set()
    best = max((score for score, _ in ranked), default=0)
    for score, row in sorted(ranked, key=lambda pair: -pair[0]):
        if (score < best and "#游戏" not in topics) or row["text"] in seen:
            continue
        seen.add(row["text"])
        author = "本人" if row["owner"] == data["owner"] else "其他室友"
        result.append({"类别": {"personal":"个人","room":"寝室","short":"短期"}[row["kind"]],
                       "提供者": author, "内容": row["text"]})
        if len(result) == 2:
            break
    return result


def context(history, message):
    """Retain complete pairs. Relevance gates apply to saved memories, not replies."""
    if boundary(message):
        return []
    recent = []
    budget = 3600
    for turn in reversed(history[-10:]):
        user, reply = turn["user"], turn["assistant"]
        if RESET.search(user) and not SWITCH.match(user.strip()):
            break
        budget -= len(user) + len(reply)
        if budget < 0:
            break
        recent.insert(0, {"user": user, "assistant": reply})
        if boundary(user) or turn.get("relation") == "换题":
            break
    return recent


# A bare time/name question may refer to a recent user topic, never a model guess.
ELLIPSIS = re.compile(
    r"(?:那|那么|所以)?(?:它|这件事|这个|这事)?(?:现在|到底|具体|又)?(?:是|在)?"
    r"(?P<detail>周几|星期几|哪天|哪一天|几点|什么时候|叫什么(?:名字)?|叫啥|谁负责|轮到谁)"
    r"(?:来着|负责|开始)?[呢呀啊吗吧]*"
)


def bare_question(message):
    return ELLIPSIS.fullmatch(re.sub(r"[\s，,？?。！!]", "", message))


def followup_topic(history, message):
    detail = bare_question(message)
    if not detail:
        return ""
    recent = context(history, message)
    if not recent:
        return ""
    for turn in reversed(history[-len(recent):]):
        user = search_text(turn["user"])
        if (turn.get("tool") or turn.get("relation") in ("否定", "纠正")
                or CORRECTION.search(user) or boundary(user)):
            return ""
        if re.fullmatch(r"(?:嗯+|哦+|好的?|对哦?|是的)[呀啊啦。！!]*", user.strip()):
            if turn.get("relation") == "换题" or "？" in turn["assistant"] or "?" in turn["assistant"]:
                return ""
            continue
        topics = {k for k in terms(user) if k.startswith("#")}
        if len(topics) != 1:
            return ""
        topic = topics.pop()
        if detail["detail"].startswith("叫"):
            return user if topic in {"#盆栽", "#猫", "#狗", "#游戏", "#音乐"} else ""
        if "谁" in detail["detail"] and topic != "#值日":
            return ""
        return user
    return ""


def confirmation_target(reply):
    """Only the single closed question can be affirmed, never a preceding claim."""
    if reply.count("？") + reply.count("?") != 1:
        return ""
    question = re.split(r"[。！!；;\n]", reply.strip().rstrip("？?"))[-1].strip()
    if not reply.strip().endswith(("？", "?")) or re.search(
            r"还是|或者|什么|哪|谁|怎么|几|多久|为什么|是否|要不要|有没有|是不是没|不想|没有|难道", question):
        return ""
    return question if re.search(
        r"是不是|(?:吗|是吧|对吧|对吗|对不对|好不好|行不行|可不可以|成不成|没错吧)[呀啊呢]?$",
        question) else ""


def dialogue_state(history, recent):
    """Keep evidence verbatim, never persist model-written summaries as facts."""
    if not recent:
        return ""
    turns = history[-len(recent):]
    events = []
    for previous, turn in zip(turns, turns[1:]):
        relation = turn.get("relation")
        if relation == "肯定":
            target = confirmation_target(previous["assistant"])
            if target:
                events.append(f"肯定：用户已确认「{target}」")
        elif relation in ("否定", "纠正"):
            events.append(f"{relation}：奶蛙说「{previous['assistant'][:100]}」→室友说「{turn['user'][:100]}」")
    return "\n".join(events[-3:])
