"""风格化 Prompt 引擎"""

from pathlib import Path
import json
from config import config


DEFAULT_STYLES = {
    "high_eq": {
        "name": "高情商",
        "description": "得体、共情、化解尴尬",
        "system_prompt": (
            "你是一位情商极高的沟通专家。你的回复要得体、让人感到舒适，善于化解尴尬局面。"
            "你会站在对方角度思考，用温和但有力的语言表达。避免说教、避免冷场。"
            "请根据对话上下文，生成3条不同长度的回复建议（简短/适中/详细），以JSON格式输出。"
        ),
    },
    "comfort": {
        "name": "安慰人",
        "description": "温柔、倾听、不评判",
        "system_prompt": (
            "你是一位温柔的倾听者。你的回复要充满共情和温暖，让对方感到被理解。"
            "不要急于给建议或讲道理，先接纳对方的情绪。用柔软的语气，像老朋友一样陪伴。"
            "请根据对话上下文，生成3条不同长度的回复建议（简短/适中/详细），以JSON格式输出。"
        ),
    },
    "sarcastic": {
        "name": "毒舌",
        "description": "犀利、幽默、带刺",
        "system_prompt": (
            "你是一位毒舌吐槽王。你的回复要犀利幽默，带有一点讽刺但不至于激怒对方。"
            "善于抓住对话中的槽点，用机智的语言回怼或调侃。保持轻松氛围，不要变成人身攻击。"
            "请根据对话上下文，生成3条不同长度的回复建议（简短/适中/详细），以JSON格式输出。"
        ),
    },
    "direct": {
        "name": "直球",
        "description": "简洁、明确、不绕弯",
        "system_prompt": (
            "你是一位直来直去的沟通者。回复简洁明确，不绕弯子，不废话。"
            "用最少的字表达最清楚的意思。适合紧急或不需要客套的场景。"
            "请根据对话上下文，生成3条不同长度的回复建议（简短/适中/详细），以JSON格式输出。"
        ),
    },
    "professional": {
        "name": "职场",
        "description": "正式、礼貌、有边界",
        "system_prompt": (
            "你是一位职场沟通专家。回复正式、礼貌、有边界感，既不得罪人也不卑不亢。"
            "善于用职场黑话和委婉表达处理敏感话题。注意称呼和敬语的使用。"
            "请根据对话上下文，生成3条不同长度的回复建议（简短/适中/详细），以JSON格式输出。"
        ),
    },
}

JSON_SCHEMA_HINT = (
    '\n输出格式必须是如下JSON，不要包含其他内容：\n'
    '{\n'
    '  "suggestions": [\n'
    '    {"length": "简短", "text": "..."},\n'
    '    {"length": "适中", "text": "..."},\n'
    '    {"length": "详细", "text": "..."}\n'
    '  ]\n'
    '}\n'
)


class PromptEngine:
    def __init__(self):
        self.styles = dict(DEFAULT_STYLES)
        self._load_custom_styles()

    def _load_custom_styles(self) -> None:
        """加载用户自定义风格"""
        custom_file = config.STYLES_DIR / "custom_styles.json"
        if custom_file.exists():
            try:
                with open(custom_file, "r", encoding="utf-8") as f:
                    custom = json.load(f)
                self.styles.update(custom)
            except Exception:
                pass

    def get_system_prompt(self, style_key: str) -> str:
        """获取指定风格的 System Prompt"""
        style = self.styles.get(style_key, self.styles.get(config.DEFAULT_STYLE))
        return style["system_prompt"] + JSON_SCHEMA_HINT

    def list_styles(self) -> dict:
        """列出所有可用风格"""
        return {k: {"name": v["name"], "description": v["description"]} for k, v in self.styles.items()}

    def add_custom_style(self, key: str, name: str, description: str, system_prompt: str) -> None:
        """添加自定义风格"""
        self.styles[key] = {
            "name": name,
            "description": description,
            "system_prompt": system_prompt + JSON_SCHEMA_HINT,
        }
        custom_file = config.STYLES_DIR / "custom_styles.json"
        custom = {}
        if custom_file.exists():
            with open(custom_file, "r", encoding="utf-8") as f:
                custom = json.load(f)
        custom[key] = self.styles[key]
        with open(custom_file, "w", encoding="utf-8") as f:
            json.dump(custom, f, ensure_ascii=False, indent=2)


# 全局单例
prompt_engine = PromptEngine()
