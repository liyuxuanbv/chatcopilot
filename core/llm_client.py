"""
LLM 统一客户端
支持国内主流大模型：DeepSeek / 通义千问 / 智谱GLM / Kimi / 豆包 / 文心一言 / Claude / OpenAI
"""

import json
import os
from typing import List, Dict, Any, Optional

from openai import OpenAI
from anthropic import Anthropic

from config import config
from core.prompt_engine import prompt_engine
from core.privacy_guard import desensitize


class LLMClient:
    def __init__(self):
        self.provider = config.LLM_PROVIDER.lower()
        self.model = config.LLM_MODEL
        self.api_key = config.LLM_API_KEY
        self.base_url = config.LLM_BASE_URL or self._default_base_url()
        self.client = self._init_client()

    def _default_base_url(self) -> str:
        urls = {
            "deepseek": "https://api.deepseek.com/v1",
            "openai": "https://api.openai.com/v1",
            "zhipu": "https://open.bigmodel.cn/api/paas/v4",
            "moonshot": "https://api.moonshot.cn/v1",
            "doubao": "https://ark.cn-beijing.volces.com/api/v3",
        }
        return urls.get(self.provider, "")

    def _init_client(self):
        if self.provider in ("anthropic",):
            return Anthropic(api_key=self.api_key)
        elif self.provider in ("qianfan",):
            # 文心一言使用 qianfan SDK 或单独封装
            try:
                import qianfan
                return qianfan.ChatCompletion(ak=self.api_key, sk="")
            except Exception:
                return None
        else:
            # DeepSeek / OpenAI / 通义 / 智谱 / Kimi / 豆包 都兼容 OpenAI SDK
            return OpenAI(api_key=self.api_key, base_url=self.base_url)

    def build_messages(self, history: List[Dict[str, str]], style: str) -> tuple:
        """
        组装消息
        :return: (system_prompt, user_content)
        """
        system = prompt_engine.get_system_prompt(style)

        # 拼接历史对话为字符串（因为部分模型不支持多轮assistant/user交替的复杂场景）
        lines = []
        for msg in history[-20:]:  # 最近20轮
            role = msg.get("speaker", "对方")
            text = msg.get("text", "")
            lines.append(f"{role}: {text}")

        user_content = "以下是对话上下文，请生成回复建议：\n\n" + "\n".join(lines)
        return system, user_content

    def generate(self, history: List[Dict[str, str]], style: str = "high_eq") -> List[Dict[str, str]]:
        """
        生成回复建议
        :return: [{"length": "简短", "text": "..."}, ...]
        """
        system, user_content = self.build_messages(history, style)

        # 脱敏后发送（保护隐私）
        user_content_safe = desensitize(user_content)

        try:
            if self.provider == "anthropic":
                return self._call_anthropic(system, user_content_safe)
            elif self.provider == "qianfan":
                return self._call_qianfan(system, user_content_safe)
            else:
                return self._call_openai_compatible(system, user_content_safe)
        except Exception as e:
            return [{"length": "错误", "text": f"LLM调用失败: {e}"}]

    def _call_openai_compatible(self, system: str, user_content: str) -> List[Dict[str, str]]:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user_content},
            ],
            temperature=0.7,
            max_tokens=800,
        )
        raw = response.choices[0].message.content
        return self._parse_json_response(raw)

    def _call_anthropic(self, system: str, user_content: str) -> List[Dict[str, str]]:
        response = self.client.messages.create(
            model=self.model,
            system=system,
            messages=[{"role": "user", "content": user_content}],
            max_tokens=800,
            temperature=0.7,
        )
        raw = response.content[0].text
        return self._parse_json_response(raw)

    def _call_qianfan(self, system: str, user_content: str) -> List[Dict[str, str]]:
        # 文心一言简单封装
        if self.client is None:
            return [{"length": "错误", "text": "文心一言SDK初始化失败"}]
        resp = self.client.do(
            model=self.model,
            messages=[
                {"role": "user", "content": f"{system}\n\n{user_content}"},
            ],
        )
        raw = resp["body"]["result"]
        return self._parse_json_response(raw)

    def _parse_json_response(self, raw: str) -> List[Dict[str, str]]:
        """解析 LLM 返回的 JSON"""
        try:
            # 先尝试直接解析
            data = json.loads(raw)
            if "suggestions" in data:
                return data["suggestions"]
        except json.JSONDecodeError:
            pass

        # 尝试提取 JSON 块
        try:
            start = raw.find("{")
            end = raw.rfind("}") + 1
            if start != -1 and end > start:
                data = json.loads(raw[start:end])
                if "suggestions" in data:
                    return data["suggestions"]
        except Exception:
            pass

        # 兜底：返回原文作为一条建议
        return [{"length": "建议", "text": raw.strip()}]

    def estimate_cost(self, input_tokens: int, output_tokens: int) -> float:
        """估算单次调用成本（人民币元），仅供参考"""
        # 价格 per 1M tokens（输入 / 输出）
        prices = {
            "deepseek-chat": (2.0, 8.0),
            "deepseek-reasoner": (4.0, 16.0),
            "gpt-4o": (35.0, 105.0),
            "gpt-4o-mini": (1.05, 4.2),
            "claude-3-5-sonnet-20241022": (21.0, 105.0),
            "glm-4": (100.0, 100.0),
            "glm-4-flash": (0.0, 0.0),
            "kimi-latest": (12.0, 12.0),
        }
        pin, pout = prices.get(self.model, (10.0, 10.0))
        cost = (input_tokens / 1_000_000) * pin + (output_tokens / 1_000_000) * pout
        return round(cost, 4)
