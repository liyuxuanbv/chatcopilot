"""隐私保护与数据脱敏"""

import re


# 敏感信息正则规则
SENSITIVE_PATTERNS = [
    (re.compile(r"1[3-9]\d{9}"), "[手机号]"),                     # 手机号
    (re.compile(r"\d{15}(\d{2}[0-9Xx])?"), "[身份证]"),           # 身份证（宽松）
    (re.compile(r"\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}"), "[银行卡]"),  # 银行卡
    (re.compile(r"wxid_[a-zA-Z0-9_-]+"), "[微信ID]"),             # 微信ID
    (re.compile(r"[a-zA-Z0-9_-]+@[a-zA-Z0-9_-]+\.[a-zA-Z0-9_-]+"), "[邮箱]"),  # 邮箱
]

# 常见中文姓名模式（简单版，用于轻度匿名化）
# 匹配：常见姓氏 + 1~2个中文字符，后面不跟中文（避免过度匹配）
_NAME_SURNAMES = "李小王张刘陈杨黄赵周吴徐孙马朱胡郭何林罗高郑梁谢宋唐许韩冯邓曹彭曾肖田董潘袁于蒋蔡余杜叶程苏魏吕丁任沈姚卢姜崔钟谭陆汪范金石廖贾夏付方白邹孟熊秦邱江尹薛闫段雷侯龙史黎贺顾毛郝龚邵万钱严覃武戴莫孔向汤"
NAME_PATTERN = re.compile(rf"[{_NAME_SURNAMES}][一-龥]{{1,2}}(?![一-龥])")
NAME_PATTERNS = [NAME_PATTERN]


def desensitize(text: str, keep_names: bool = False) -> str:
    """
    对文本进行脱敏处理
    :param text: 原始文本
    :param keep_names: 是否保留人名（默认替换）
    :return: 脱敏后的文本
    """
    result = text
    for pattern, replacement in SENSITIVE_PATTERNS:
        result = pattern.sub(replacement, result)

    if not keep_names:
        for pattern in NAME_PATTERNS:
            result = pattern.sub("[姓名]", result)

    return result


def is_sensitive(text: str) -> bool:
    """检查文本是否包含敏感信息"""
    for pattern, _ in SENSITIVE_PATTERNS:
        if pattern.search(text):
            return True
    return False
