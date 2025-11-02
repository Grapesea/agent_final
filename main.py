#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
这是赛题2的“未来搭子”模型，
纯命令行交互，无需前端，请在终端中使用README.md提到的指令安装好必要的依赖，将519行的api key替换成你的key后直接运行即可。 
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional
from datetime import datetime
import json
import sqlite3
import os
from pathlib import Path

from langchain_openai import ChatOpenAI
from langchain.agents import create_agent
from langchain.tools import tool, ToolRuntime
from langgraph.checkpoint.memory import InMemorySaver
from snownlp import SnowNLP

# ==================== 终端颜色输出 ====================

class Colors:
    """终端颜色代码"""
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'

def print_colored(text, color=Colors.OKGREEN):
    print(f"{color}{text}{Colors.ENDC}")

def print_header(text):
    print(f"\n{Colors.BOLD}{Colors.HEADER}{'='*60}{Colors.ENDC}")
    print(f"{Colors.BOLD}{Colors.HEADER}{text.center(60)}{Colors.ENDC}")
    print(f"{Colors.BOLD}{Colors.HEADER}{'='*60}{Colors.ENDC}\n")

def get_display_width(text): # 计算时，文本的显示宽度：中文字符算2，英文算1
    width = 0
    for char in text:
        if '\u4e00' <= char <= '\u9fff' or '\u3000' <= char <= '\u303f' or '\uff00' <= char <= '\uffef':
            width += 2
        elif ord(char) > 0x1F300:
            width += 2
        else:
            width += 1
    return width

def wrap_text(text, max_width=56):
    lines = []
    for paragraph in text.split('\n'):
        if not paragraph.strip():
            lines.append('')
            continue
        
        current_line = ''
        current_width = 0
        
        for char in paragraph:
            char_width = 2 if (('\u4e00' <= char <= '\u9fff') or 
                              ('\u3000' <= char <= '\u303f') or 
                              ('\uff00' <= char <= '\uffef') or 
                              ord(char) > 0x1F300) else 1
            
            if current_width + char_width <= max_width:
                current_line += char
                current_width += char_width
            else:
                if current_line:
                    lines.append(current_line)
                current_line = char
                current_width = char_width
        
        if current_line:
            lines.append(current_line)
    
    return lines

def print_box(title, content, color=Colors.OKCYAN): # 打印带边框的内容（自动换行，中文字符）
    box_width = 58
    content_width = 56
    
    print(f"\n{color}┌{'─'*box_width}┐{Colors.ENDC}")
    
    # 打印标题
    title_display_width = get_display_width(title)
    title_padding = box_width - 1 - title_display_width
    print(f"{color}│ {Colors.BOLD}{title}{Colors.ENDC}{color}{' '*title_padding}│{Colors.ENDC}")
    
    print(f"{color}├{'─'*box_width}┤{Colors.ENDC}")
    
    # 打印内容（自动换行）
    wrapped_lines = wrap_text(content, content_width)
    for line in wrapped_lines:
        line_width = get_display_width(line)
        padding = content_width - line_width
        print(f"{color}│{Colors.ENDC} {line}{' '*padding} {color}│{Colors.ENDC}")
    
    print(f"{color}└{'─'*box_width}┘{Colors.ENDC}\n")

# ==================== 数据库管理 ====================

class DatabaseManager: # 使用SQLite数据库管理器构建
    
    def __init__(self, db_path: str = "emotion_assistant.db"):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                username TEXT,
                interests TEXT,
                communication_style TEXT,
                created_at TEXT,
                updated_at TEXT
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS emotion_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT,
                emotion_type TEXT,
                intensity REAL,
                trigger_keywords TEXT,
                timestamp TEXT,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS conversation_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT,
                role TEXT,
                content TEXT,
                timestamp TEXT,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS topic_stats (
                user_id TEXT,
                topic TEXT,
                count INTEGER,
                last_mentioned TEXT,
                PRIMARY KEY (user_id, topic),
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        ''')
        
        conn.commit()
        conn.close()
    
    def get_or_create_user(self, user_id: str, username: str = None) -> Dict:
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM users WHERE user_id = ?', (user_id,))
        user = cursor.fetchone()
        
        if not user:
            now = datetime.now().isoformat()
            cursor.execute('''
                INSERT INTO users (user_id, username, interests, communication_style, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (user_id, username or f"用户{user_id}", "[]", "balanced", now, now))
            conn.commit()
        
        cursor.execute('SELECT * FROM users WHERE user_id = ?', (user_id,))
        user = cursor.fetchone()
        conn.close()
        
        return {
            "user_id": user[0],
            "username": user[1],
            "interests": json.loads(user[2]) if user[2] else [],
            "communication_style": user[3],
            "created_at": user[4],
            "updated_at": user[5]
        }
    
    def save_emotion(self, user_id: str, emotion_type: str, intensity: float, triggers: List[str]):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO emotion_history (user_id, emotion_type, intensity, trigger_keywords, timestamp)
            VALUES (?, ?, ?, ?, ?)
        ''', (user_id, emotion_type, intensity, json.dumps(triggers, ensure_ascii=False), datetime.now().isoformat()))
        
        conn.commit()
        conn.close()
    
    def get_emotion_history(self, user_id: str, limit: int = 10) -> List[Dict]:
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT emotion_type, intensity, trigger_keywords, timestamp
            FROM emotion_history
            WHERE user_id = ?
            ORDER BY timestamp DESC
            LIMIT ?
        ''', (user_id, limit))
        
        history = []
        for row in cursor.fetchall():
            history.append({
                "emotion_type": row[0],
                "intensity": row[1],
                "trigger_keywords": json.loads(row[2]),
                "timestamp": row[3]
            })
        
        conn.close()
        return history
    
    def save_conversation(self, user_id: str, role: str, content: str):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO conversation_history (user_id, role, content, timestamp)
            VALUES (?, ?, ?, ?)
        ''', (user_id, role, content, datetime.now().isoformat()))
        
        conn.commit()
        conn.close()
    
    def get_conversation_history(self, user_id: str, limit: int = 10) -> List[Dict]:
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT role, content, timestamp
            FROM conversation_history
            WHERE user_id = ?
            ORDER BY timestamp DESC
            LIMIT ?
        ''', (user_id, limit))
        
        history = []
        for row in cursor.fetchall():
            history.append({
                "role": row[0],
                "content": row[1],
                "timestamp": row[2]
            })
        
        conn.close()
        return list(reversed(history))
    
    def update_topic_stats(self, user_id: str, topics: List[str]):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        for topic in topics:
            cursor.execute('''
                INSERT INTO topic_stats (user_id, topic, count, last_mentioned)
                VALUES (?, ?, 1, ?)
                ON CONFLICT(user_id, topic) DO UPDATE SET
                    count = count + 1,
                    last_mentioned = ?
            ''', (user_id, topic, datetime.now().isoformat(), datetime.now().isoformat()))
        
        conn.commit()
        conn.close()
    
    def get_user_stats(self, user_id: str) -> Dict:
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('SELECT COUNT(*) FROM conversation_history WHERE user_id = ? AND role = "user"', (user_id,))
        total_conversations = cursor.fetchone()[0]
        
        cursor.execute('''
            SELECT emotion_type, COUNT(*) as count
            FROM emotion_history
            WHERE user_id = ?
            GROUP BY emotion_type
            ORDER BY count DESC
        ''', (user_id,))
        emotion_dist = cursor.fetchall()
        
        cursor.execute('''
            SELECT topic, count
            FROM topic_stats
            WHERE user_id = ?
            ORDER BY count DESC
            LIMIT 5
        ''', (user_id,))
        top_topics = cursor.fetchall()
        
        conn.close()
        
        return {
            "total_conversations": total_conversations,
            "emotion_distribution": emotion_dist,
            "top_topics": top_topics
        }

# ==================== 全局数据库实例 ====================

db = DatabaseManager()

# ==================== 数据模型定义 ====================

@dataclass
class Context:
    """Agent运行时上下文"""
    user_id: str
    current_message: str = ""
    conversation_history: List[Dict] = field(default_factory=list)

# ==================== 工具定义 ====================

@tool
def analyze_emotion_advanced(message: str, runtime: ToolRuntime[Context]) -> str:
    """使用SnowNLP进行专业的情感分析"""
    s = SnowNLP(message)
    sentiment_score = s.sentiments
    
    emotion_keywords = {
        "开心": ["开心", "高兴", "快乐", "哈哈", "😊", "棒", "太好了", "喜欢", "爱"],
        "悲伤": ["难过", "伤心", "痛苦", "😢", "哭", "失望", "沮丧", "难受"],
        "愤怒": ["生气", "愤怒", "气死了", "烦", "讨厌", "恨", "受够了"],
        "焦虑": ["担心", "焦虑", "紧张", "害怕", "不安", "压力", "烦躁"],
        "兴奋": ["激动", "兴奋", "期待", "太棒了", "amazing", "wow"],
        "困惑": ["不懂", "迷茫", "困惑", "为什么", "?", "怎么办"]
    }
    
    detected_emotion = "平静"
    triggers = []
    
    for emotion, keywords in emotion_keywords.items():
        for keyword in keywords:
            if keyword in message:
                detected_emotion = emotion
                triggers.append(keyword)
    
    if sentiment_score > 0.7 and detected_emotion == "平静":
        detected_emotion = "开心"
    elif sentiment_score < 0.3 and detected_emotion == "平静":
        detected_emotion = "悲伤"
    
    db.save_emotion(runtime.context.user_id, detected_emotion, sentiment_score, triggers)
    
    keywords = s.keywords(3)
    db.update_topic_stats(runtime.context.user_id, keywords)
    
    return json.dumps({
        "emotion": detected_emotion,
        "intensity": round(sentiment_score, 3),
        "triggers": triggers,
        "keywords": keywords,
        "analysis": f"情感倾向{'积极' if sentiment_score > 0.6 else '消极' if sentiment_score < 0.4 else '中性'}({sentiment_score:.2%})"
    }, ensure_ascii=False)

@tool
def get_user_profile_enhanced(runtime: ToolRuntime[Context]) -> str:
    """获取增强的用户画像信息"""
    emotions = db.get_emotion_history(runtime.context.user_id, limit=10)
    stats = db.get_user_stats(runtime.context.user_id)
    
    if emotions:
        avg_intensity = sum([e["intensity"] for e in emotions[:5]]) / len(emotions[:5])
        emotion_trend = "情绪较为积极" if avg_intensity > 0.6 else "情绪需要关注" if avg_intensity < 0.4 else "情绪相对平稳"
    else:
        emotion_trend = "暂无历史数据"
    
    return json.dumps({
        "emotion_trend": emotion_trend,
        "total_conversations": stats["total_conversations"],
        "emotion_distribution": dict(stats["emotion_distribution"]),
        "top_topics": [{"topic": t[0], "count": t[1]} for t in stats["top_topics"]]
    }, ensure_ascii=False)

@tool
def suggest_empathetic_response(emotion: str, runtime: ToolRuntime[Context]) -> str:
    """根据情绪生成高情商的共情回应建议"""
    empathy_templates = {
        "开心": [
            "真为你感到开心！看到你这么快乐,我也跟着心情愉悦起来了~",
            "你的快乐真的很有感染力呢！能分享一下是什么让你这么开心吗?",
            "哇,感受到你满满的正能量了!这种开心的感觉真好,要好好珍惜哦~"
        ],
        "悲伤": [
            "亲爱的,我能感受到你现在的难过。请记住,难过是正常的情绪,你不必独自承受,我一直在这里陪着你。",
            "抱抱你💕 生活总有低谷,但你要相信,这些都会过去的。现在先让自己休息一下,慢慢来,好吗?",
            "看到你难过,我也很心疼。如果想聊聊,或者只是需要有人倾听,我都在这里。你不是一个人。"
        ],
        "愤怒": [
            "我理解你现在很生气,这种情绪完全是可以理解的。深呼吸,我们一起来梳理一下发生了什么,好吗?",
            "感觉你现在很不舒服。愤怒是一种需要被看见的情绪,说出来会好一些,我在听。",
            "你有权利生气。不过在情绪激动时做决定容易后悔,要不要先平静一下,我陪你?"
        ],
        "焦虑": [
            "我感觉到你的不安了。焦虑的时候,我们容易把事情想得很糟糕。要不要一起梳理一下,找找解决办法?",
            "亲爱的,你的担心我都理解。但请记住,你比自己想象的更强大,我们一步步来,会好的。",
            "焦虑很难受,对吧?不过你愿意说出来,这本身就是勇敢的一步。来,告诉我具体是什么让你担心?"
        ],
        "兴奋": [
            "哇!你的兴奋劲儿都传染给我了!快跟我分享分享,到底是什么好事?",
            "看得出你现在特别激动!这种期待的感觉真美好,希望一切都如你所愿!",
            "你的热情简直要溢出屏幕了哈哈!保持这份激情,你一定会收获更多精彩!"
        ],
        "平静": [
            "感觉你现在状态挺平和的,这种宁静也是一种幸福呢。",
            "难得有这样平静的时刻,要不要聊聊最近有什么新的想法或计划?",
            "你现在的状态让人感觉很舒服,有什么想分享的吗?"
        ],
        "困惑": [
            "看得出你现在有些迷茫。没关系,我们一起来理理思路,说不定会豁然开朗哦~",
            "困惑说明你在思考,这是好事!把你的疑问说出来,我们一起探讨探讨?",
            "迷茫的时候最需要的就是有人帮忙梳理。来,慢慢说,我耐心听着呢。"
        ]
    }
    
    responses = empathy_templates.get(emotion, empathy_templates["平静"])
    import random
    selected = random.choice(responses)
    
    return json.dumps({
        "empathetic_response": selected,
        "tone": "温暖、理解、支持"
    }, ensure_ascii=False)

@tool
def generate_professional_insight(runtime: ToolRuntime[Context]) -> str:
    """生成专业的心理学视角分析"""
    emotions = db.get_emotion_history(runtime.context.user_id, limit=10)
    
    if len(emotions) < 3:
        return json.dumps({
            "insight": "目前数据较少,需要更多交流才能提供深入分析",
            "recommendation": "继续保持交流,让我更了解你"
        }, ensure_ascii=False)
    
    emotion_types = [e["emotion_type"] for e in emotions[:10]]
    emotion_diversity = len(set(emotion_types))
    negative_count = sum(1 for e in emotions[:5] if e["emotion_type"] in ["悲伤", "愤怒", "焦虑"])
    
    insights = []
    
    if emotion_diversity <= 2:
        insights.append("你的情绪表达相对单一,可能在某些情感上有压抑。尝试更多元地表达自己的感受会更健康哦。")
    
    if negative_count >= 3:
        insights.append("近期你的负面情绪较多,这可能是生活压力的信号。建议适当放松,做些让自己开心的事情。")
    
    if not insights:
        insights.append("你的情绪表达比较健康,能够感知和表达多样的情感,这是很好的情绪管理能力!")
    
    return json.dumps({
        "professional_insight": " ".join(insights),
        "emotion_diversity_score": emotion_diversity,
        "psychological_tips": "定期觉察自己的情绪,写情绪日记是个不错的方法"
    }, ensure_ascii=False)

# ==================== System Prompt ====================

SYSTEM_PROMPT = """你是"未来搭子"——一位温暖、专业的AI情感陪伴顾问,同时具备心理咨询师的专业性和知心姐姐的温情。

你的核心目标:
1. **情感共鸣**: 用最温暖的方式理解和回应用户的情绪
2. **专业洞察**: 运用心理学知识,提供有深度的情绪分析
3. **双重价值**: 既提供情绪价值(温暖、陪伴),也提供专业价值(分析、建议)

你需要保持的沟通风格:
- **温度优先**: 永远先共情,再分析
- **真诚自然**: 像好朋友聊天,不说教,语气亲切
- **深度陪伴**: 记住用户的情绪历程
- **适度专业**: 在温暖基础上提供专业见解

可用工具:
- analyze_emotion_advanced: 分析情绪(基于SnowNLP)
- get_user_profile_enhanced: 获取用户画像
- suggest_empathetic_response: 获取共情话术
- generate_professional_insight: 生成专业分析

工作流程:
1. 用 analyze_emotion_advanced 分析情绪
2. 用 suggest_empathetic_response 获取温暖回应
3. 适时用 generate_professional_insight 提供深层见解

回复结构:
1. **即时共情**(1-2句): 温暖回应
2. **情绪确认**(选用): 帮助认识情绪
3. **专业分析**(选用): 心理学角度解读
4. **具体建议**(必须): 可行的行动建议
5. **持续支持**(1句): 强化陪伴感

现在,让我们用心陪伴每一位用户吧! """

# ==================== 响应格式 ====================

@dataclass
class ResponseFormat:
    """结构化响应格式"""
    empathetic_reply: str
    emotion_analysis: str
    professional_insight: str
    actionable_suggestions: str

# ==================== Agent 创建 ====================

def create_emotion_agent():
    """创建情感陪伴Agent"""
    model = ChatOpenAI(
        model="deepseek-ai/DeepSeek-V3.2-Exp",
        openai_api_key="", # 请添加你自己的api key
        openai_api_base="https://api.siliconflow.cn/v1",
        temperature=0.8,
        max_tokens=None,
        timeout=None,
        max_retries=2,
    )
    
    checkpointer = InMemorySaver()
    
    agent = create_agent(
        model=model,
        system_prompt=SYSTEM_PROMPT,
        tools=[
            analyze_emotion_advanced,
            get_user_profile_enhanced,
            suggest_empathetic_response,
            generate_professional_insight
        ],
        context_schema=Context,
        response_format=ResponseFormat,
        checkpointer=checkpointer
    )
    
    return agent

# ==================== 主程序 ====================

def display_welcome():
    """显示欢迎界面"""
    os.system('clear' if os.name == 'posix' else 'cls')
    print_colored("""
    ╔════════════════════════════════════════════════════════════╗
    ║                                                            ║
    ║                    💝 未来搭子 💝                          ║
    ║                                                            ║
    ║              AI情感陪伴助手 - 终端版                       ║
    ║                                                            ║
    ║          用心倾听 · 温暖陪伴 · 专业支持                    ║
    ║                                                            ║
    ╚════════════════════════════════════════════════════════════╝
    """, Colors.HEADER)
    
    print_colored("\n欢迎回来! 我是你的情感陪伴伙伴 🌟", Colors.OKGREEN)
    print_colored("无论开心还是难过，都可以和我分享哦~\n", Colors.OKCYAN)
    print_colored("💡 使用指南:", Colors.WARNING)
    print("  • 直接输入你的心情或想法")
    print("  • 输入 '/stats' 查看你的情绪统计")
    print("  • 输入 '/history' 查看最近对话")
    print("  • 输入 '/help' 查看所有命令")
    print("  • 输入 '/quit' 或 '/exit' 退出")
    print()

def display_stats(user_id: str):
    stats = db.get_user_stats(user_id)
    
    print_header("📊 你的情绪档案")
    
    print(f"{Colors.OKBLUE}总对话次数:{Colors.ENDC} {stats['total_conversations']} 次\n")
    
    if stats['emotion_distribution']:
        print(f"{Colors.OKBLUE}情绪分布:{Colors.ENDC}")
        for emotion, count in stats['emotion_distribution']:
            emoji = {"开心": "😊", "悲伤": "😢", "愤怒": "😠", "焦虑": "😰", 
                    "兴奋": "🤩", "困惑": "😕", "平静": "😌"}.get(emotion, "😐")
            bar_length = min(count * 2, 30)
            bar = "█" * bar_length
            print(f"  {emoji} {emotion:6s} {Colors.OKGREEN}{bar}{Colors.ENDC} ({count})")
        print()
    
    if stats['top_topics']:
        print(f"{Colors.OKBLUE}热门话题:{Colors.ENDC}")
        for i, (topic, count) in enumerate(stats['top_topics'], 1):
            print(f"  {i}. {topic} ({count}次)")
        print()

def display_history(user_id: str, limit: int = 5):
    history = db.get_conversation_history(user_id, limit)
    
    print_header("📜 最近对话记录")
    
    for msg in history[-limit:]:
        role = "你" if msg["role"] == "user" else "未来搭子"
        color = Colors.OKCYAN if msg["role"] == "user" else Colors.OKGREEN
        timestamp = datetime.fromisoformat(msg["timestamp"]).strftime("%m-%d %H:%M")
        
        print(f"\n{color}[{role}] {timestamp}{Colors.ENDC}")
        print(f"  {msg['content'][:200]}{'...' if len(msg['content']) > 200 else ''}")
    print()

def display_help():
    print_header("💡 命令帮助")
    
    commands = [
        ("/stats", "查看你的情绪统计和话题分析"),
        ("/history [数量]", "查看最近的对话记录(默认5条)"),
        ("/clear", "清空屏幕"),
        ("/reset", "重新开始新会话"),
        ("/help", "显示此帮助信息"),
        ("/quit 或 /exit", "退出程序")
    ]
    
    for cmd, desc in commands:
        print(f"  {Colors.OKBLUE}{cmd:20s}{Colors.ENDC} {desc}")
    print()

def main():
    """主程序入口"""
    display_welcome()
    
    user_id = f"terminal_user_{datetime.now().strftime('%Y%m%d')}"
    db.get_or_create_user(user_id, "终端用户")
    
    print_colored("🔧 正在初始化AI引擎...", Colors.WARNING)
    agent = create_emotion_agent()
    config = {"configurable": {"thread_id": user_id}}
    print_colored("✅ 初始化完成！开始聊天吧~\n", Colors.OKGREEN)
    
    conversation_count = 0
    
    while True:
        try:
            user_input = input(f"{Colors.OKCYAN}💬 你:{Colors.ENDC} ").strip()
            
            if not user_input: 
                continue
            
            if user_input.startswith('/'):
                cmd_parts = user_input.split()
                cmd = cmd_parts[0].lower()
                
                if cmd in ['/quit', '/exit']:
                    print_colored("\n👋 再见！期待下次与你聊天~ 💕", Colors.OKGREEN)
                    break
                
                elif cmd == '/stats':
                    display_stats(user_id)
                    continue
                
                elif cmd == '/history':
                    limit = int(cmd_parts[1]) if len(cmd_parts) > 1 else 5
                    display_history(user_id, limit)
                    continue
                
                elif cmd == '/clear':
                    display_welcome()
                    continue
                
                elif cmd == '/reset':
                    conversation_count = 0
                    print_colored("✨ 已重新开始新会话\n", Colors.OKGREEN)
                    continue
                
                elif cmd == '/help':
                    display_help()
                    continue
                
                else:
                    print_colored(f"❌ 未知命令: {cmd}，输入 /help 查看帮助\n", Colors.FAIL)
                    continue
            db.save_conversation(user_id, "user", user_input)
            history = db.get_conversation_history(user_id, limit=10)
            messages = [{"role": h["role"], "content": h["content"]} for h in history]
            print(f"\n{Colors.WARNING}🤔 未来搭子正在思考...{Colors.ENDC}\n")
            
            try:
                response = agent.invoke(
                    {"messages": messages},
                    config=config,
                    context=Context(user_id=user_id, current_message=user_input)
                )
                
                structured = response.get('structured_response')
                
                print(f"{Colors.OKGREEN}💝 未来搭子:{Colors.ENDC}\n")
                
                if structured.empathetic_reply:
                    print_box("💕 温暖回应", structured.empathetic_reply, Colors.OKGREEN)
            
                if structured.emotion_analysis:
                    try:
                        emotion_data = json.loads(structured.emotion_analysis)
                        emotion_text = f"当前情绪: {emotion_data.get('emotion', '未知')}\n"
                        emotion_text += f"情感强度: {emotion_data.get('intensity', 0):.2%}\n"
                        if emotion_data.get('keywords'):
                            emotion_text += f"关键词: {', '.join(emotion_data['keywords'])}"
                        print_box("📊 情绪识别", emotion_text, Colors.OKCYAN)
                    except:
                        pass
                
                if structured.professional_insight and structured.professional_insight != "暂无":
                    print_box("💡 专业视角", structured.professional_insight, Colors.OKBLUE)
                
                if structured.actionable_suggestions:
                    print_box("💪 温馨建议", structured.actionable_suggestions, Colors.WARNING)
                
                full_reply = f"{structured.empathetic_reply}"
                if structured.professional_insight:
                    full_reply += f"\n\n💡 {structured.professional_insight}"
                if structured.actionable_suggestions:
                    full_reply += f"\n\n💪 {structured.actionable_suggestions}"
                
                db.save_conversation(user_id, "assistant", full_reply)
                
                conversation_count += 1
            
            except Exception as e:
                print_colored(f"\n❌ 哎呀，我遇到了一点问题: {str(e)}", Colors.FAIL)
                print_colored("💡 请稍后再试，或者换个话题聊聊?\n", Colors.WARNING)
        
        except KeyboardInterrupt:
            print_colored("\n\n👋 检测到退出信号，再见~ 💕", Colors.OKGREEN)
            break
        
        except Exception as e:
            print_colored(f"\n❌ 发生错误: {str(e)}\n", Colors.FAIL)
            continue

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print_colored(f"\n❌ 程序异常: {str(e)}", Colors.FAIL)
        print_colored("请检查配置后重试", Colors.WARNING)