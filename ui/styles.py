# -*- coding: utf-8 -*-
"""
LN4 先锋暗黑 × 荧光青柠视觉组件、排版清洗与状态标签模块（赵殷昊维护）。
灵感源自 landonorris.com：深炭黑碳纤维基底、#D2FF00 荧光青柠高能点睛、
纯本地无衬线与等宽字体栈（零外链依赖，断网秒开）、高对比度交互态与中文化文案格式化。
所有自定义函数严格以 _zyh 结尾。
"""

from datetime import datetime
from html import escape
import re
import streamlit as st

from services.exporter import (
    DIFFICULTY_CN_MAP,
    RESOURCE_STATUS_CN_MAP,
    SOURCE_CN_MAP,
    STATUS_CN_MAP,
    format_plan_reason_zyh,
)

TAG_CN_MAP: dict[str, str] = {
    "tutorial": "教程",
    "guide": "指南",
    "practice": "实战练习",
    "project": "项目实战",
    "reference": "参考手册",
    "beginner": "入门",
    "intermediate": "进阶",
    "advanced": "高阶",
    "awesome": "精选合集",
    "algorithms": "算法",
    "algorithm": "算法",
    "notes": "笔记",
    "local_note": "本地笔记",
}


def inject_custom_css_zyh() -> None:
    """注入 LN4 高对比度主按钮、禁用态置灰、清晰暗色控件边框与微光卡片动效。"""
    st.html(
        """
        <style>
        /* 仅对可用态主按钮应用荧光青柠底配深炭黑粗字 */
        button[kind="primary"]:not(:disabled),
        button[data-testid="stBaseButton-primary"]:not(:disabled),
        button[data-testid="stBaseButton-primaryFormSubmit"]:not(:disabled) {
            background-color: #D2FF00 !important;
            color: #111112 !important;
            border: 1px solid #D2FF00 !important;
            font-weight: 700 !important;
            letter-spacing: 0.02em !important;
            transition: transform 0.16s ease, box-shadow 0.2s ease, background-color 0.16s ease !important;
        }
        button[kind="primary"]:not(:disabled):hover,
        button[data-testid="stBaseButton-primary"]:not(:disabled):hover,
        button[data-testid="stBaseButton-primaryFormSubmit"]:not(:disabled):hover {
            background-color: #E2FF4D !important;
            color: #09090A !important;
            box-shadow: 0 0 18px rgba(210, 255, 0, 0.34) !important;
            transform: translateY(-1px) !important;
        }
        button[kind="primary"]:not(:disabled) p,
        button[data-testid="stBaseButton-primary"]:not(:disabled) p,
        button[data-testid="stBaseButton-primaryFormSubmit"]:not(:disabled) p,
        button[kind="primary"]:not(:disabled) span,
        button[data-testid="stBaseButton-primary"]:not(:disabled) span,
        button[data-testid="stBaseButton-primaryFormSubmit"]:not(:disabled) span {
            color: #111112 !important;
            font-weight: 700 !important;
        }

        /* 禁用按钮明确置灰，防止误以为可点击 */
        button:disabled,
        button[data-testid="stBaseButton-primary"]:disabled,
        button[data-testid="stBaseButton-secondary"]:disabled {
            background-color: #20221E !important;
            color: #6B6F66 !important;
            border: 1px solid #2E302B !important;
            box-shadow: none !important;
            transform: none !important;
            opacity: 0.55 !important;
            cursor: not-allowed !important;
        }
        button:disabled p,
        button:disabled span {
            color: #6B6F66 !important;
            font-weight: 500 !important;
        }

        /* 次级按钮与链接按钮暗色工业质感 + 荧光青柠悬停边 */
        button[kind="secondary"]:not(:disabled),
        button[data-testid="stBaseButton-secondary"]:not(:disabled),
        a[data-testid="stBaseLinkButton-secondary"] {
            border-color: #353831 !important;
            transition: border-color 0.18s ease, box-shadow 0.18s ease !important;
        }
        button[kind="secondary"]:not(:disabled):hover,
        button[data-testid="stBaseButton-secondary"]:not(:disabled):hover,
        a[data-testid="stBaseLinkButton-secondary"]:hover {
            border-color: #D2FF00 !important;
            color: #D2FF00 !important;
            box-shadow: 0 0 12px rgba(210, 255, 0, 0.16) !important;
        }

        /* 提升深色背景下未勾选复选框与单选圆圈的边框可见度 */
        label[data-baseweb="checkbox"]:has(input:not(:checked)) > span:first-child,
        label[data-baseweb="radio"]:has(input:not(:checked)) > div:first-child {
            border: 1.5px solid #848A7C !important;
            background-color: #161815 !important;
        }
        label[data-baseweb="checkbox"]:hover > span:first-child,
        label[data-baseweb="radio"]:hover > div:first-child {
            border-color: #D2FF00 !important;
        }

        /* 边框卡片悬停微光效果 */
        div[data-testid="stVerticalBlockBorderWrapper"] {
            transition: border-color 0.2s ease, box-shadow 0.2s ease;
        }
        div[data-testid="stVerticalBlockBorderWrapper"]:hover {
            border-color: rgba(210, 255, 0, 0.34) !important;
        }

        /* Metric KPI 卡片碳纤深底 */
        div[data-testid="stMetric"] {
            background: linear-gradient(155deg, #1B1C19 0%, #141513 100%) !important;
            border-color: #2E302B !important;
            transition: border-color 0.2s ease, transform 0.18s ease;
        }
        div[data-testid="stMetric"]:hover {
            border-color: rgba(210, 255, 0, 0.5) !important;
            transform: translateY(-1px);
        }
        div[data-testid="stMetricValue"] {
            letter-spacing: -0.02em;
        }

        /* 侧边栏单选导航悬停高亮 */
        section[data-testid="stSidebar"] label[data-baseweb="radio"] {
            border-radius: 6px;
            padding: 6px 10px;
            transition: background-color 0.15s ease;
        }
        section[data-testid="stSidebar"] label[data-baseweb="radio"]:hover {
            background-color: rgba(210, 255, 0, 0.08);
        }

        /* 页面 Hero 横幅与呼吸状态灯 */
        @keyframes ln4Pulse {
            0%, 100% { opacity: 1; box-shadow: 0 0 0 0 rgba(210, 255, 0, 0.65); }
            50% { opacity: 0.65; box-shadow: 0 0 0 5px rgba(210, 255, 0, 0); }
        }
        .ln4-hero {
            position: relative;
            overflow: hidden;
            background:
                radial-gradient(circle at 92% -10%, rgba(210, 255, 0, 0.15), transparent 46%),
                linear-gradient(135deg, #181917 0%, #111112 65%, #161814 100%);
            border: 1px solid #2E302B;
            border-left: 3px solid #D2FF00;
            border-radius: 6px;
            padding: 18px 22px 16px 22px;
            margin-bottom: 14px;
        }
        .ln4-hero::after {
            content: "";
            position: absolute;
            inset: 0;
            background-image:
                linear-gradient(rgba(255, 255, 255, 0.022) 1px, transparent 1px),
                linear-gradient(90deg, rgba(255, 255, 255, 0.022) 1px, transparent 1px);
            background-size: 24px 24px;
            pointer-events: none;
        }
        .ln4-hero-inner {
            position: relative;
            z-index: 1;
            display: flex;
            justify-content: space-between;
            align-items: flex-end;
            gap: 14px;
            flex-wrap: wrap;
        }
        .ln4-kicker {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            font-family: 'Cascadia Mono', 'Consolas', 'Courier New', monospace;
            font-size: 11px;
            font-weight: 600;
            letter-spacing: 0.12em;
            color: #D2FF00;
            margin-bottom: 6px;
        }
        .ln4-dot {
            width: 7px;
            height: 7px;
            border-radius: 50%;
            background: #D2FF00;
            display: inline-block;
            animation: ln4Pulse 2.2s infinite;
        }
        .ln4-title {
            font-family: 'Segoe UI', 'Microsoft YaHei', 'PingFang SC', sans-serif;
            font-size: 25px;
            font-weight: 800;
            line-height: 1.2;
            letter-spacing: -0.02em;
            color: #F4F5F0;
            margin: 0 0 5px 0;
        }
        .ln4-sub {
            font-size: 13.5px;
            color: #A4A89E;
            margin: 0;
        }
        .ln4-pills {
            display: flex;
            gap: 8px;
            flex-wrap: wrap;
            align-items: center;
        }
        .ln4-pill {
            font-size: 11.5px;
            font-weight: 600;
            padding: 4px 10px;
            border-radius: 3px;
            border: 1px solid #353831;
            background: rgba(17, 17, 18, 0.78);
            color: #E5E7DF;
        }
        .ln4-pill-lime {
            border-color: rgba(210, 255, 0, 0.55);
            color: #D2FF00;
            background: rgba(210, 255, 0, 0.09);
        }
        .ln4-brand {
            background: linear-gradient(135deg, #191B17 0%, #0E0F0E 100%);
            border: 1px solid #2A2C27;
            border-top: 2px solid #D2FF00;
            border-radius: 6px;
            padding: 14px 14px 12px 14px;
            margin-bottom: 12px;
        }
        .ln4-brand-code {
            font-family: 'Cascadia Mono', 'Consolas', 'Courier New', monospace;
            font-size: 10.5px;
            letter-spacing: 0.12em;
            color: #D2FF00;
            display: flex;
            align-items: center;
            gap: 6px;
            margin-bottom: 4px;
        }
        .ln4-brand-name {
            font-family: 'Segoe UI', 'Microsoft YaHei', sans-serif;
            font-size: 20px;
            font-weight: 800;
            letter-spacing: 0.05em;
            color: #F4F5F0;
            line-height: 1.1;
        }
        .ln4-brand-tag {
            font-size: 12px;
            color: #989B92;
            margin-top: 4px;
        }
        </style>
        """
    )


def render_sidebar_brand_zyh() -> None:
    """渲染侧边栏顶部简洁现代品牌卡片。"""
    st.html(
        """
        <div class="ln4-brand">
            <div class="ln4-brand-code"><span class="ln4-dot"></span>智能学习助手</div>
            <div class="ln4-brand-name">CS-PLANNER</div>
            <div class="ln4-brand-tag">工科多源资源与动态规划系统</div>
        </div>
        """
    )


def format_node_status_zyh(status: str) -> str:
    """将数据库知识点状态枚举转换为中文展示文本（复用统一映射表）。"""
    return STATUS_CN_MAP.get(status, status or "未知")


def format_source_cn_zyh(source: str) -> str:
    """将资源来源枚举转换为中文标签（支持筛选器全部选项）。"""
    if source == "全部":
        return "全部来源"
    return SOURCE_CN_MAP.get(source, source or "其他")


def format_difficulty_cn_zyh(difficulty: str) -> str:
    """将难度分级英文枚举转换为中文标签。"""
    return DIFFICULTY_CN_MAP.get(difficulty, difficulty or "未知")


def format_resource_status_cn_zyh(status: str) -> str:
    """将资源收藏状态枚举转换为中文标签（支持筛选器全部选项）。"""
    if status == "全部":
        return "全部状态"
    return RESOURCE_STATUS_CN_MAP.get(status, status or "未知")


def format_tag_cn_zyh(tag: str) -> str:
    """将常见英文资源标签翻译为自然中文，同时保留专有技术词。"""
    cleaned = sanitize_badge_text_zyh(tag)
    return TAG_CN_MAP.get(cleaned.lower(), cleaned)


def format_datetime_cn_zyh(iso_str: str) -> str:
    """将 ISO 时间字符串格式化为简洁中文（如 12月01日 19:33）。"""
    raw = str(iso_str or "").strip()
    if not raw:
        return "未知时间"
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt.strftime("%m月%d日 %H:%M")
    except ValueError:
        return raw[:16].replace("T", " ")


def is_seed_disclaimer_note_zyh(note: str) -> bool:
    """判断资源 notes 字段是否为种子数据的内置免责说明，避免误填进用户个人笔记框。"""
    text = str(note or "").strip()
    if not text:
        return False
    markers = ("精选静态导航", "非实时统计", "预置演示评分", "不代表实时统计")
    return any(m in text for m in markers)


def format_task_badge_md_zyh(task_type: str) -> str:
    """返回日程任务类型的 Markdown 语义彩色徽章。"""
    mapping = {
        "remedial": ":red-badge[:material/healing: 卡壳补弱]",
        "review": ":orange-badge[:material/history: 遗忘复习]",
        "learn": ":blue-badge[:material/auto_stories: 新学任务]",
    }
    return mapping.get(task_type, f":gray-badge[{task_type or '任务'}]")


def sanitize_resource_desc_zyh(description: str, max_len: int = 160) -> str:
    """清洗并截断 GitHub 仓库简介，拦截全角空格填充、私用区字符与生僻字 SEO 刷榜乱码。"""
    if not isinstance(description, str) or not description.strip():
        return "暂无简介"
    text = re.split(r"\u3000{3,}|={2,}\s*[^\x00-\x7f]{10,}", description, maxsplit=1)[0]
    text = re.sub(r"[\x00-\x1f\x7f-\x9f\ue000-\uf8ff]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return "（原仓库简介包含异常刷榜字符，已自动过滤）"
    if len(text) > max_len:
        text = text[:max_len].rstrip(" ,，、;；") + "…"
    return text.replace("$", r"\$")


def sanitize_badge_text_zyh(text: str, max_len: int = 24) -> str:
    """清洗徽章内文本，避免括号或换行破坏 Streamlit Markdown 徽章渲染。"""
    cleaned = re.sub(r"[\[\]\r\n:]+", " ", str(text or "")).strip()
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len] + "…"
    return cleaned or "标签"


def format_source_badge_md_zyh(source: str) -> str:
    """返回多源资源类型的 Markdown 语义彩色徽章。"""
    mapping = {
        "github": ":violet-badge[:material/code: GitHub 开源]",
        "curated": ":blue-badge[:material/verified: 精选导航]",
        "local_note": ":green-badge[:material/description: 本地笔记]",
    }
    return mapping.get(source, f":gray-badge[{source or '其他'}]")


def render_page_header_zyh(
    title: str,
    subtitle: str,
    icon: str,
    badges: list[tuple[str, str, str]] | None = None,
) -> None:
    """渲染碳纤维暗黑风页面顶部 Hero 横幅：状态灯、清晰中文标题与功能标签。"""
    code_map = {
        ":material/dashboard:": "01 · 学情总览",
        ":material/explore:": "02 · 多源资源库",
        ":material/calendar_month:": "03 · 动态学习规划",
        ":material/quiz:": "04 · 自测与错题本",
        ":material/tune:": "05 · 报告与设置",
    }
    kicker = code_map.get(icon, "CS-PLANNER")
    pills_html = ""
    if badges:
        parts = []
        for idx, (label, _, _) in enumerate(badges):
            cls = "ln4-pill ln4-pill-lime" if idx == 0 else "ln4-pill"
            parts.append(f'<span class="{cls}">{escape(label)}</span>')
        pills_html = f'<div class="ln4-pills">{"".join(parts)}</div>'

    st.html(
        f"""
        <div class="ln4-hero">
            <div class="ln4-hero-inner">
                <div>
                    <div class="ln4-kicker"><span class="ln4-dot"></span>{escape(kicker)}</div>
                    <h1 class="ln4-title">{escape(title)}</h1>
                    <p class="ln4-sub">{escape(subtitle)}</p>
                </div>
                {pills_html}
            </div>
        </div>
        """
    )
