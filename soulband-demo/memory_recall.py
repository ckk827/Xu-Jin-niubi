"""Local recall. Never send chat text to the room host to search memories."""
import re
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

    "饮食": r"吃什么|吃点|口味|忌口|早餐|午餐|晚餐|早饭|午饭|晚饭|夜宵|点餐|点外卖|辣椒|怕辣|吃辣|吃素|不吃|爱吃|推荐.{0,4}菜",
    "音乐": r"音乐|听歌|歌手|听谁唱|的歌|歌曲|歌单",
    "盆栽": r"盆栽|绿植|盆花|植物",
    "猫": r"猫咪|小猫|家猫|养的猫|的猫|猫叫|猫粮|猫猫",
    "狗": r"狗狗|小狗|家狗|养的狗|的狗|狗叫|狗粮",
    "考试": r"考试|测验|期[中末]考|备考|应考",
    "值日": r"值日|值班|轮值|打扫|大扫除|搞卫生",
}
SWITCH = re.compile(r"^(?:我们)?(?:换个话题|换个话头|聊点别的)[，,。！!：:\s]+(.+)$")
LISTEN = re.compile(r"不(?:想要|需要|用|要).{0,5}(?:建议|办法|分析|道理)|别.{0,4}(?:建议|分析|讲道理)|只想.{0,5}(?:倾诉|吐槽|说说)|听我说")
CORRECTION = re.compile(r"记错|改名|改叫|说错|不是[^，,。？?]{1,16}[，,]?(?:而?是|叫)")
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


def recall(data, message):
    message = search_text(message)
    if boundary(message) or CORRECTION.search(message):
        return []
    query = terms(message)
    if not query:
        return []
    now = time.time()
    ranked = []
    topics = {w for w in query if w.startswith("#")}
    for row in data["items"]:
        if row["expires"] and row["expires"] <= now:
            continue
        if row["owner"] != data["owner"] and ("#游戏" in topics or re.search(r"我(?!们)", message)):
            continue
        keys = terms(row["text"])
        matched = query & keys
        if topics and not matched.intersection(topics) and any(w.startswith("#") for w in keys):
            continue
        if matched:
            score = sum(3 if w.startswith("#") else 2 for w in matched)
            ranked.append((score, row))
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
    """Keep explicit follow-ups, cut off prior topics after a correction."""
    if boundary(message):
        return []
    recent = []
    budget = 3600
    focus = terms(message)
    follow = FOLLOW.match(message.strip()) or GAME_QUESTION.search(message)
    turns = history[-6:]
    for index in reversed(range(len(turns))):
        turn = turns[index]
        user, reply = turn["user"], turn["assistant"]
        if RESET.search(search_text(user)):
            break
        related = focus & terms(search_text(user))
        if not related and (FOLLOW.match(user.strip()) or CORRECTION.search(user)):
            for earlier in reversed(turns[:index]):
                if boundary(earlier["user"]):
                    break
                related = focus & terms(earlier["user"])
                if related or not (FOLLOW.match(earlier["user"].strip()) or CORRECTION.search(earlier["user"])):
                    break
        if GAME_QUESTION.search(message) and not related and not GAME_QUESTION.search(user):
            break
        if not follow and not related:
            if recent or turn.get("grounded") or any(w.startswith("#") for w in focus):
                break
        budget -= len(user) + len(reply)
        if budget < 0:
            break
        recent.insert(0, {"user": user, "assistant": reply})
        if boundary(user):
            break
        focus.update(terms(user))
        follow = FOLLOW.match(user.strip()) or CORRECTION.search(user)
    return recent
