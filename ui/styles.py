# -*- coding: utf-8 -*-
"""
现代学术学习工作台视觉组件、双模主题适配与文本清洗模块（赵殷昊维护）。
自动感知 Streamlit 浅色（默认）/ 深色主题，提供清爽易读的页面顶栏、侧边栏品牌卡、
中文枚举与标签翻译、GitHub 刷榜简介防乱码清洗。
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


def is_dark_theme_zyh() -> bool:
    """安全检测当前是否处于深色主题，便于 HTML 卡片与 ECharts 图表自动适配配色。"""
    try:
        return getattr(st.context.theme, "type", "light") == "dark"
    except Exception:
        return False


def inject_custom_css_zyh() -> None:
    """注入轻量双模适配样式：精致学习卡片层次、清晰禁用态与柔和悬停反馈。"""
    dark = is_dark_theme_zyh()
    hero_bg = (
        "linear-gradient(135deg, #1E293B 0%, #0F172A 100%)"
        if dark
        else "linear-gradient(135deg, #FFFFFF 0%, #F1F5FF 100%)"
    )
    hero_border = "#334155" if dark else "#DBEAFE"
    accent = "#3B82F6" if dark else "#2563EB"
    title_col = "#F8FAFC" if dark else "#0F172A"
    sub_col = "#94A3B8" if dark else "#475569"
    pill_bg = "rgba(30, 41, 59, 0.85)" if dark else "#FFFFFF"
    pill_border = "#334155" if dark else "#CBD5E1"
    pill_text = "#E2E8F0" if dark else "#334155"
    pill_hi_bg = "rgba(59, 130, 246, 0.16)" if dark else "#EFF6FF"
    pill_hi_border = "rgba(96, 165, 250, 0.5)" if dark else "#BFDBFE"
    pill_hi_text = "#93C5FD" if dark else "#1D4ED8"
    brand_bg = "#162033" if dark else "#FFFFFF"
    brand_border = "#334155" if dark else "#E2E8F0"
    card_bg = "#1E293B" if dark else "#FFFFFF"
    card_hover_border = "rgba(59, 130, 246, 0.55)" if dark else "#93C5FD"
    card_shadow = "0 1px 3px rgba(0, 0, 0, 0.25)" if dark else "0 1px 3px rgba(15, 23, 42, 0.05)"

    st.html(
        f"""
        <style>
        /* 卡片清爽层级与微阴影 */
        div[data-testid="stVerticalBlockBorderWrapper"] {{
            background-color: {card_bg};
            box-shadow: {card_shadow};
            transition: border-color 0.16s ease, box-shadow 0.16s ease;
        }}
        div[data-testid="stVerticalBlockBorderWrapper"]:hover {{
            border-color: {card_hover_border} !important;
        }}

        /* Metric KPI 卡片精致留白与清晰对比 */
        div[data-testid="stMetric"] {{
            background-color: {card_bg};
            box-shadow: {card_shadow};
            transition: border-color 0.16s ease;
        }}
        div[data-testid="stMetric"]:hover {{
            border-color: {card_hover_border} !important;
        }}

        /* 禁用按钮清晰置灰 */
        button:disabled {{
            opacity: 0.48 !important;
            cursor: not-allowed !important;
        }}

        /* 提升未勾选复选框与单选圆圈在纯白/深色卡片上的清晰度 */
        label[data-baseweb="checkbox"]:has(input:not(:checked)) > span:first-child,
        label[data-baseweb="radio"]:has(input:not(:checked)) > div:first-child {{
            border: 1.5px solid {"#64748B" if dark else "#94A3B8"} !important;
        }}

        /* 侧边栏导航项柔和悬停 */
        section[data-testid="stSidebar"] label[data-baseweb="radio"] {{
            border-radius: 8px;
            padding: 5px 10px;
            transition: background-color 0.14s ease;
        }}
        section[data-testid="stSidebar"] label[data-baseweb="radio"]:hover {{
            background-color: {pill_hi_bg};
        }}

        /* 页面顶部学习工作台横幅（紧凑克制、视觉重心清晰） */
        .cs-hero {{
            background: {hero_bg};
            border: 1px solid {hero_border};
            border-left: 4px solid {accent};
            border-radius: 10px;
            padding: 16px 20px;
            margin-bottom: 14px;
            box-shadow: {card_shadow};
        }}
        .cs-hero-inner {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 14px;
            flex-wrap: wrap;
        }}
        .cs-kicker {{
            font-size: 12px;
            font-weight: 600;
            letter-spacing: 0.04em;
            color: {accent};
            margin-bottom: 4px;
        }}
        .cs-title {{
            font-family: 'Segoe UI', 'Microsoft YaHei', 'PingFang SC', sans-serif;
            font-size: 22px;
            font-weight: 700;
            line-height: 1.25;
            color: {title_col};
            margin: 0 0 4px 0;
        }}
        .cs-sub {{
            font-size: 13px;
            color: {sub_col};
            margin: 0;
        }}
        .cs-pills {{
            display: flex;
            gap: 8px;
            flex-wrap: wrap;
            align-items: center;
        }}
        .cs-pill {{
            font-size: 12px;
            font-weight: 500;
            padding: 4px 10px;
            border-radius: 999px;
            border: 1px solid {pill_border};
            background: {pill_bg};
            color: {pill_text};
        }}
        .cs-pill-primary {{
            border-color: {pill_hi_border};
            background: {pill_hi_bg};
            color: {pill_hi_text};
            font-weight: 600;
        }}

        /* 侧边栏简洁品牌块 */
        .cs-brand {{
            background: {brand_bg};
            border: 1px solid {brand_border};
            border-top: 3px solid {accent};
            border-radius: 10px;
            padding: 12px 14px;
            margin-bottom: 12px;
            box-shadow: {card_shadow};
        }}
        .cs-brand-kicker {{
            font-size: 11px;
            font-weight: 600;
            color: {accent};
            margin-bottom: 2px;
        }}
        .cs-brand-name {{
            font-family: 'Segoe UI', 'Microsoft YaHei', sans-serif;
            font-size: 18px;
            font-weight: 800;
            letter-spacing: 0.02em;
            color: {title_col};
            line-height: 1.2;
        }}
        .cs-brand-tag {{
            font-size: 12px;
            color: {sub_col};
            margin-top: 3px;
        }}
        </style>
        """
    )


def render_sidebar_brand_zyh() -> None:
    """渲染侧边栏顶部简洁学术品牌卡。"""
    st.html(
        """
        <div class="cs-brand">
            <div class="cs-brand-kicker">工科智能学习工作台</div>
            <div class="cs-brand-name">CS-Planner</div>
            <div class="cs-brand-tag">多源资源聚合 · 遗忘曲线动态规划</div>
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
    """渲染清爽紧凑的双模学习工作台页面顶栏。"""
    code_map = {
        ":material/dashboard:": "学情总览 · OVERVIEW",
        ":material/explore:": "资源探索 · RESOURCES",
        ":material/calendar_month:": "学习规划 · PLANNER",
        ":material/quiz:": "自测巩固 · QUIZ & NOTES",
        ":material/tune:": "导出设置 · EXPORT & SETTINGS",
    }
    kicker = code_map.get(icon, "CS-PLANNER")
    pills_html = ""
    if badges:
        parts = []
        for idx, (label, _, _) in enumerate(badges):
            cls = "cs-pill cs-pill-primary" if idx == 0 else "cs-pill"
            parts.append(f'<span class="{cls}">{escape(label)}</span>')
        pills_html = f'<div class="cs-pills">{"".join(parts)}</div>'

    st.html(
        f"""
        <div class="cs-hero">
            <div class="cs-hero-inner">
                <div>
                    <div class="cs-kicker">{escape(kicker)}</div>
                    <h1 class="cs-title">{escape(title)}</h1>
                    <p class="cs-sub">{escape(subtitle)}</p>
                </div>
                {pills_html}
            </div>
        </div>
        """
    )
