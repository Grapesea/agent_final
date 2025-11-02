# 未来搭子 - AI情感陪伴助手

## 项目简介

> 本项目是Soul app的智能体大赛初赛中我提交的一个非常简陋的稿子，也经过了claude润色，所以代码里面AI成分比较浓.

**未来搭子**是一款终端命令行交互的AI情感陪伴助手，结合了：

- **情感共鸣**：温暖、真诚的对话风格
- **专业分析**：基于SnowNLP的情绪识别与心理学视角
- **长期记忆**：SQLite数据库存储用户情绪历程
- **个性化服务**：根据用户画像提供定制化建议

## 核心功能

### 1. 智能情绪分析

- 使用SnowNLP进行中文情感分析
- 识别7种基础情绪：开心、悲伤、愤怒、焦虑、兴奋、困惑、平静
- 提取情绪触发关键词和主题

### 2. 高情商共情回应

- 根据用户情绪生成温暖的回应
- 多样化的共情话术模板
- 自然流畅的对话风格

### 3. 用户画像管理

- 持久化存储对话历史
- 情绪历程追踪
- 话题偏好统计

### 4. 专业心理学洞察

- 情绪多样性分析
- 负面情绪预警
- 个性化心理建议

## Quick Start

### 环境要求

- Python 3.8+
- 终端支持UTF-8编码（推荐使用Linux/macOS终端或Windows Terminal）

### 安装步骤

1. **克隆/下载代码**

   ```bash
   # 将代码保存为 emotion_assistant.py
   ```

2. **安装依赖**

   ```bash
   pip install -r requirements.txt
   ```

   或手动安装：

   ```bash
   pip install langchain langchain-openai langgraph snownlp
   ```

3. **配置API密钥**

   打开 `emotion_assistant.py`，找到第519行：

   ```python
   model = ChatOpenAI(
       model="deepseek-ai/DeepSeek-V3.2-Exp",
       openai_api_key="",  # 填入你的API密钥
       openai_api_base="https://api.siliconflow.cn/v1",
       ...
   )
   ```

   将 `openai_api_key=""` 替换为你的实际密钥：

   ```python
   openai_api_key="sk-xxxxxxxxxxxxxx",
   ```

4. **运行程序**

   ```bash
   python emotion_assistant.py
   ```

## 📖 使用指南

### 基础对话

直接输入你的心情或想法即可开始对话：

```
💬 你: 今天面试失败了，感觉好沮丧...

💝 未来搭子:
┌──────────────────────────────────────────────────────────┐
│ 💕 温暖回应                                               │
├──────────────────────────────────────────────────────────┤
│ 亲爱的,我能感受到你现在的难过。请记住,难过是正常的情绪  │
│ ,你不必独自承受,我一直在这里陪着你。                     │
└──────────────────────────────────────────────────────────┘
```

### 命令系统

| 命令 | 功能 | 示例 |
|------|------|------|
| `/stats` | 查看情绪统计 | `/stats` |
| `/history [数量]` | 查看对话历史 | `/history 10` |
| `/clear` | 清空屏幕 | `/clear` |
| `/reset` | 重新开始会话 | `/reset` |
| `/help` | 查看帮助 | `/help` |
| `/quit` 或 `/exit` | 退出程序 | `/quit` |

### 情绪统计示例

```
📊 你的情绪档案
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

总对话次数: 15 次

情绪分布:
  😊 开心   ████████████ (6)
  😢 悲伤   ████████ (4)
  😰 焦虑   ████ (2)
  😌 平静   ██████ (3)

热门话题:
  1. 工作 (8次)
  2. 生活 (5次)
  3. 学习 (3次)
```

## 技术架构

### 技术栈

- **LangChain**: Agent框架和工具链
- **LangGraph**: 对话流程管理
- **SnowNLP**: 中文情感分析
- **SQLite**: 本地数据持久化
- **DeepSeek V3.2-Exp**: 大语言模型（通过SiliconFlow API）

### 核心模块

```
main.py
├── DatabaseManager      # 数据库管理（用户、情绪、对话历史）
├── Context             # Agent运行时上下文
├── Tools               # 工具集
│   ├── analyze_emotion_advanced      # 情绪分析
│   ├── get_user_profile_enhanced     # 用户画像
│   ├── suggest_empathetic_response   # 共情建议
│   └── generate_professional_insight # 专业洞察
├── create_emotion_agent # Agent创建器
└── main()              # 主程序入口
```

### 数据库设计

```sql
-- 用户表
CREATE TABLE users (
    user_id TEXT PRIMARY KEY,
    username TEXT,
    interests TEXT,
    communication_style TEXT,
    created_at TEXT,
    updated_at TEXT
);

-- 情绪历史
CREATE TABLE emotion_history (
    id INTEGER PRIMARY KEY,
    user_id TEXT,
    emotion_type TEXT,
    intensity REAL,
    trigger_keywords TEXT,
    timestamp TEXT
);

-- 对话历史
CREATE TABLE conversation_history (
    id INTEGER PRIMARY KEY,
    user_id TEXT,
    role TEXT,
    content TEXT,
    timestamp TEXT
);

-- 话题统计
CREATE TABLE topic_stats (
    user_id TEXT,
    topic TEXT,
    count INTEGER,
    last_mentioned TEXT
);
```

## 配置说明

### API配置

项目默认使用SiliconFlow提供的DeepSeek模型API，你也可以更换为其他兼容OpenAI格式的API：

```python
model = ChatOpenAI(
    model="你的模型名称",
    openai_api_key="你的API密钥",
    openai_api_base="API基础URL",
    temperature=0.8,  # 温度参数，控制回复的创造性
    max_retries=2,    # 重试次数
)
```

### 获取API密钥

1. 访问 [SiliconFlow官网](https://siliconflow.cn)
2. 注册并创建API密钥
3. 将密钥填入代码第519行

## 常见问题

### Q1: 安装snownlp时出错？

**A**: SnowNLP依赖某些C扩展，可能需要编译环境：

**Windows用户**:

```bash
# 安装Visual C++ Build Tools
# 或使用预编译wheel
pip install snownlp -i https://pypi.tuna.tsinghua.edu.cn/simple
```

**Linux/macOS用户**:

```bash
# 确保有Python开发包
sudo apt-get install python3-dev  # Ubuntu/Debian
brew install python              # macOS
```

### Q2: 终端显示乱码？

**A**: 确保终端编码为UTF-8：

```bash
# Linux/macOS
export LANG=zh_CN.UTF-8

# Windows
chcp 65001
```

推荐使用Windows Terminal或现代终端工具。

### Q3: API调用失败？

**A**: 检查以下几点：

1. API密钥是否正确
2. 网络连接是否正常
3. API额度是否充足
4. 尝试增加 `max_retries` 参数

### Q4: 数据库文件在哪里？

**A**: 数据库文件 `emotion_assistant.db` 会在程序运行目录自动创建。你可以使用SQLite工具查看数据。

## 自定义扩展

### 添加新情绪类型

1. 在 `analyze_emotion_advanced` 中添加关键词
2. 在 `suggest_empathetic_response` 中添加回应模板

### 添加新工具

```python
@tool
def your_custom_tool(runtime: ToolRuntime[Context]) -> str:
    """你的工具描述"""
    # 工具实现
    return json.dumps({"result": "data"}, ensure_ascii=False)

# 在create_emotion_agent中注册
tools=[..., your_custom_tool]
```

### 更换大模型

只需修改 `create_emotion_agent` 函数中的模型配置即可支持任何兼容OpenAI API的模型。

## 许可证

MIT Licensed.
