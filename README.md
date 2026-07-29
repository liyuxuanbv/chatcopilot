# 🤖 ChatCopilot — 辅助聊天 Agent

基于**屏幕视觉捕获**的智能聊天回复助手。框定 QQ/微信聊天区域，自动识别对话内容，实时生成多风格回复建议。

## 效果演示

```
[对方] 我最近好烦啊，又被老板骂了
[对方] 感觉做什么都不顺

--- ChatCopilot 自动弹出 ---
┌─ 💬 高情商 ──────────────────────────┐
│ 简短 │ 抱抱你，辛苦了                  │
│ 适中 │ 被批评确实不好受，你愿意跟我说说  │
│      │ 具体发生了什么吗？我听着呢        │
│ 详细 │ 听你这么说，我能感觉到你心情真的  │
│      │ 很糟糕。被领导批评谁都会难过...    │
│      │          [📋 复制]              │
└──────────────────────────────────────┘
```

## 功能特性

| 功能 | 说明 |
|------|------|
| 👁️ ROI 框定监视 | 鼠标框选聊天区域，Agent 像摄像头一样持续盯着 |
| 🔍 OCR 文字识别 | 基于 RapidOCR，纯 CPU 运行，中文识别准确 |
| 🎭 多风格回复 | 高情商 / 安慰 / 毒舌 / 直球 / 职场，一键切换 |
| 🧠 多模型支持 | DeepSeek / 通义千问 / 智谱GLM / Kimi / 豆包 / Claude / GPT |
| 💾 本地数据存储 | SQLite 记录所有对话，支持导出微调数据集 |
| 🧹 自动清理 | 会话结束后自动清除临时垃圾，只保留文字记录 |
| 🔒 隐私保护 | 截图仅存内存不落盘、敏感信息脱敏、SQLite 加密 |

## 技术架构

```
┌─────────────────────────────────┐
│  UI (PyQt6) — 悬浮窗 + 系统托盘   │
├─────────────────────────────────┤
│  LLM Client — DeepSeek/通义/... │
├─────────────────────────────────┤
│  Memory & Dataset — SQLite       │
├─────────────────────────────────┤
│  Chat Parser — 气泡解析 + 去重   │
├─────────────────────────────────┤
│  OCR Engine — RapidOCR           │
├─────────────────────────────────┤
│  Screen Watcher — ROI 持续监视   │
└─────────────────────────────────┘
```

## 快速开始

### 环境要求
- Windows 10/11
- Python 3.10+
- 一个聊天大模型的 API Key（推荐 [DeepSeek](https://platform.deepseek.com)，便宜好用）

### 安装

```bash
cd D:\第一个agent\chatcopilot
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
```

### 配置

复制 `.env.example` 为 `.env`，填入你的 API Key：

```ini
LLM_PROVIDER=deepseek
LLM_MODEL=deepseek-chat
LLM_API_KEY=sk-xxxxxxxxxxxxxxxx   # ← 改成你的
```

### 启动

```bash
python main.py
```

1. 全屏遮罩出现 → 用鼠标框选 QQ/微信的**消息区域**
2. 按 **Enter** 确认
3. 右下角出现绿色托盘图标，表示监视已开启
4. 对方发消息时，屏幕右侧自动弹出回复建议

### 操作指南

| 操作 | 方式 |
|------|------|
| 切换风格 | 右键托盘图标 → 切换风格 |
| 暂停/恢复 | 右键托盘图标 → 暂停监视 |
| 重新框选 | 右键托盘 → 退出 → 重新 `python main.py` |
| 导出数据 | 右键托盘 → 导出数据集 |
| 清理缓存 | 右键托盘 → 一键清理缓存 |
| 退出 | 右键托盘 → ❌ 退出，或 `Ctrl+C` |

## 支持的模型

| 供应商 | 模型 | 默认 Base URL |
|--------|------|--------------|
| DeepSeek | `deepseek-chat` | `https://api.deepseek.com/v1` |
| 阿里通义千问 | `qwen-max` | OpenAI 兼容 |
| 智谱 GLM | `glm-4` | `https://open.bigmodel.cn/api/paas/v4` |
| Kimi | `kimi-latest` | `https://api.moonshot.cn/v1` |
| 豆包 | `doubao-pro-32k` | `https://ark.cn-beijing.volces.com/api/v3` |
| OpenAI | `gpt-4o` | `https://api.openai.com/v1` |
| Anthropic | `claude-3-5-sonnet` | — |

只需在 `.env` 中切换 `LLM_PROVIDER` 和 `LLM_MODEL` 即可。

## 项目结构

```
chatcopilot/
├── main.py                   # 入口文件
├── config.py                 # 配置管理（所有数据落 D 盘）
├── .env.example              # 配置文件模板
├── core/
│   ├── screen_watcher.py     # ROI 持续监视 + 帧间差分
│   ├── ocr_engine.py         # OCR 识别
│   ├── chat_parser.py        # 对话解析 + 去重
│   ├── memory_store.py       # SQLite 存储
│   ├── dataset_exporter.py   # 微调数据集导出
│   ├── prompt_engine.py      # 风格 Prompt 管理
│   ├── llm_client.py         # 多模型统一接口
│   ├── privacy_guard.py      # 隐私脱敏
│   ├── session_manager.py    # 会话生命周期
│   └── cleanup_engine.py     # 自动清理
├── ui/
│   ├── calibration_widget.py # ROI 框选界面
│   ├── overlay_window.py     # 悬浮建议窗
│   └── tray_app.py           # 系统托盘
└── data/                     # 运行时数据（自动创建）
```

## 自定义回复风格

在 `styles/` 目录下创建 `custom_styles.json`：

```json
{
  "my_style": {
    "name": "我的风格",
    "description": "自定义描述",
    "system_prompt": "你的 System Prompt..."
  }
}
```

或者在 `core/prompt_engine.py` 中修改 `DEFAULT_STYLES`。

## 导出微调数据集

右键托盘 → 导出数据集，支持：

- **ShareGPT** (JSONL) — 最通用的微调格式
- **Alpaca** (JSONL) — instruction/input/output 格式
- **CSV** — 便于人工审查

导出的数据会自动脱敏（手机号、身份证等替换为占位符）。

## 常见问题

**Q: 悬浮窗看不到？**
确保 `python main.py` 是在虚拟环境中运行。如果还是看不到，终端会打印建议内容作为保底。

**Q: OCR 识别不准？**
调整框选的区域，确保只包含消息气泡，不要包含头像、菜单栏等干扰元素。

**Q: API 调用报错？**
检查 `.env` 中的 `LLM_API_KEY` 是否正确，以及网络能否访问对应厂商的 API。

**Q: 如何卸载？**
直接删除 `D:\第一个agent\chatcopilot\` 整个目录即可，所有数据都在里面。

## License

MIT
