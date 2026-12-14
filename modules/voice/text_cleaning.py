"""复用组内数据底座中的评论清洗规则。"""
import re

URL_RE = re.compile(r"https?://\S+|www\.\S+")
TOPIC_PAIR_RE = re.compile(r"#[^#\n]{1,40}#")
TOPIC_TOKEN_RE = re.compile(r"#[^\s#]{1,40}")
MENTION_RE = re.compile(r"@[\w一-鿿\-]+")
EMOJI_RE = re.compile(
    "[\U0001F000-\U0001FAFF\u2600-\u27BF\u2190-\u21FF\u2B00-\u2BFF\uFE0F\u200D\u20E3]+"
)
WS_RE = re.compile(r"\s+")

STOP_TEXTS = {
    "蹲", "回", "1", "2", "3", "哈哈", "哈哈哈", "哈哈哈哈", "是的", "对啊", "对",
    "什么", "？？？", "！！！", "...", "来了", "打卡", "收藏", "马住", "码住",
    "求链接", "链接", "同问", "+1", "dd", "dddd", "ddddd", "111", "222",
}


def clean_text(raw: str) -> str:
    text = (raw or "").replace("\u200b", "").replace("\xa0", " ")
    text = URL_RE.sub(" ", text)
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.I)
    for pattern in (TOPIC_PAIR_RE, TOPIC_TOKEN_RE, MENTION_RE, EMOJI_RE):
        text = pattern.sub(" ", text)
    return WS_RE.sub(" ", text.replace("#", " ")).strip()
