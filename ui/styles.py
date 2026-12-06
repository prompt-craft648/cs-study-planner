# -*- coding: utf-8 -*-
"""
现代学术学习工作台视觉组件、多色调切换体系与文本清洗模块（赵殷昊维护）。
内置 4 套高对比护眼浅色方案（晴空钴蓝 / 森系墨绿 / 暖纸书卷 / 极简紫韵），
保证顶栏、侧边栏、画布、按钮与 4 张 ECharts 图表 100% 同步换肤，零对比度冲突。
所有自定义函数严格以 _zyh 结尾。
"""

from datetime import datetime
from html import escape
import re
from typing import Any
import streamlit as st

from services.exporter import (
    DIFFICULTY_CN_MAP,
    RESOURCE_STATUS_CN_MAP,
    SOURCE_CN_MAP,
    STATUS_CN_MAP,
    format_plan_reason_zyh,
)

DEFAULT_THEME_PRESET = "晴空钴蓝"

THEME_PRESETS: dict[str, dict[str, Any]] = {
    "晴空钴蓝": {
        "label": "晴空钴蓝（经典学术）",
        "accent": "#2563EB",
        "accent_hover": "#1D4ED8",
        "accent_soft": "#EFF6FF",
        "accent_border": "#BFDBFE",
        "accent_text": "#1D4ED8",
        "app_bg": "#F8FAFC",
        "sidebar_bg": "#F1F5F9",
        "hero_bg": "linear-gradient(135deg, #FFFFFF 0%, #EFF6FF 100%)",
        "hero_border": "#DBEAFE",
        "chart_lines": ["#2563EB", "#DC2626", "#059669", "#D97706", "#7C3AED"],
        "dag_learning": ("#EFF6FF", "#1D4ED8", "#2563EB"),
    },
    "森系墨绿": {
        "label": "森系墨绿（护眼专注）",
        "accent": "#059669",
        "accent_hover": "#047857",
        "accent_soft": "#ECFDF5",
        "accent_border": "#A7F3D0",
        "accent_text": "#047857",
        "app_bg": "#F4FAF7",
        "sidebar_bg": "#EAF4EF",
        "hero_bg": "linear-gradient(135deg, #FFFFFF 0%, #ECFDF5 100%)",
        "hero_border": "#D1FAE5",
        "chart_lines": ["#059669", "#DC2626", "#0284C7", "#D97706", "#7C3AED"],
        "dag_learning": ("#ECFDF5", "#047857", "#059669"),
    },
    "暖纸书卷": {
        "label": "暖纸书卷（温和阅读）",
        "accent": "#C2410C",
        "accent_hover": "#9A3412",
        "accent_soft": "#FFF7ED",
        "accent_border": "#FED7AA",
        "accent_text": "#9A3412",
        "app_bg": "#FCFBF7",
        "sidebar_bg": "#F5F0E6",
        "hero_bg": "linear-gradient(135deg, #FFFFFF 0%, #FFF7ED 100%)",
        "hero_border": "#FFEDD5",
        "chart_lines": ["#C2410C", "#059669", "#2563EB", "#D97706", "#7C3AED"],
        "dag_learning": ("#FFF7ED", "#9A3412", "#C2410C"),
    },
    "极简紫韵": {
        "label": "极简紫韵（现代极客）",
        "accent": "#6D28D9",
        "accent_hover": "#5B21B6",
        "accent_soft": "#F5F3FF",
        "accent_border": "#DDD6FE",
        "accent_text": "#5B21B6",
        "app_bg": "#FAF9FF",
        "sidebar_bg": "#F2EFFB",
        "hero_bg": "linear-gradient(135deg, #FFFFFF 0%, #F5F3FF 100%)",
        "hero_border": "#EDE9FE",
        "chart_lines": ["#6D28D9", "#DC2626", "#059669", "#2563EB", "#D97706"],
        "dag_learning": ("#F5F3FF", "#5B21B6", "#6D28D9"),
    },
}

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


def get_theme_preset_names_zyh() -> list[str]:
    """返回所有可选界面色调方案名称列表。"""
    return list(THEME_PRESETS.keys())


def format_theme_preset_label_zyh(preset_key: str) -> str:
    """将色调方案键名格式化为带场景说明的中文选项标签。"""
    preset = THEME_PRESETS.get(preset_key)
    return str(preset["label"]) if preset else preset_key


def get_active_theme_zyh() -> dict[str, Any]:
    """读取当前会话选中的界面色调配置字典，默认返回晴空钴蓝。"""
    try:
        chosen = st.session_state.get("ui_theme_preset", DEFAULT_THEME_PRESET)
    except Exception:
        chosen = DEFAULT_THEME_PRESET
    return THEME_PRESETS.get(str(chosen), THEME_PRESETS[DEFAULT_THEME_PRESET])


def inject_custom_css_zyh() -> None:
    """根据当前所选色调注入统一浅色学术工作台样式（主按钮、画布、侧边栏、卡片与顶栏）。"""
    t = get_active_theme_zyh()
    accent = t["accent"]
    accent_hover = t["accent_hover"]
    accent_soft = t["accent_soft"]
    accent_border = t["accent_border"]
    accent_text = t["accent_text"]
    app_bg = t["app_bg"]
    sidebar_bg = t["sidebar_bg"]
    hero_bg = t["hero_bg"]
    hero_border = t["hero_border"]

    st.html(
        f"""
        <style>
        /* 画布与侧边栏色调同步 */
        .stApp {{
            background-color: {app_bg};
        }}
        section[data-testid="stSidebar"] {{
            background-color: {sidebar_bg};
        }}

        /* 可用态主按钮统一跟随当前色调，保持高对比纯白文字 */
        button[kind="primary"]:not(:disabled),
        button[data-testid="stBaseButton-primary"]:not(:disabled),
        button[data-testid="stBaseButton-primaryFormSubmit"]:not(:disabled) {{
            background-color: {accent} !important;
            border-color: {accent} !important;
            color: #FFFFFF !important;
            font-weight: 600 !important;
            transition: background-color 0.15s ease, box-shadow 0.15s ease !important;
        }}
        button[kind="primary"]:not(:disabled):hover,
        button[data-testid="stBaseButton-primary"]:not(:disabled):hover,
        button[data-testid="stBaseButton-primaryFormSubmit"]:not(:disabled):hover {{
            background-color: {accent_hover} !important;
            border-color: {accent_hover} !important;
            box-shadow: 0 2px 10px rgba(15, 23, 42, 0.12) !important;
        }}
        button[kind="primary"]:not(:disabled) p,
        button[data-testid="stBaseButton-primary"]:not(:disabled) p,
        button[data-testid="stBaseButton-primaryFormSubmit"]:not(:disabled) p,
        button[kind="primary"]:not(:disabled) span,
        button[data-testid="stBaseButton-primary"]:not(:disabled) span,
        button[data-testid="stBaseButton-primaryFormSubmit"]:not(:disabled) span {{
            color: #FFFFFF !important;
        }}

        /* 次级按钮与链接按钮悬停色调呼应 */
        button[kind="secondary"]:not(:disabled):hover,
        button[data-testid="stBaseButton-secondary"]:not(:disabled):hover,
        a[data-testid="stBaseLinkButton-secondary"]:hover {{
            border-color: {accent} !important;
            color: {accent_text} !important;
            background-color: {accent_soft} !important;
        }}

        /* 卡片清爽层级与微阴影 */
        div[data-testid="stVerticalBlockBorderWrapper"] {{
            background-color: #FFFFFF;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
            transition: border-color 0.15s ease, box-shadow 0.15s ease;
        }}
        div[data-testid="stVerticalBlockBorderWrapper"]:hover {{
            border-color: {accent_border} !important;
        }}

        /* Metric KPI 卡片纯白底色与清晰层次 */
        div[data-testid="stMetric"] {{
            background-color: #FFFFFF;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
            transition: border-color 0.15s ease;
        }}
        div[data-testid="stMetric"]:hover {{
            border-color: {accent_border} !important;
        }}

        /* 禁用按钮清晰置灰 */
        button:disabled {{
            opacity: 0.48 !important;
            cursor: not-allowed !important;
        }}

        /* 提升未勾选复选框与单选圆圈在纯白卡片上的清晰度 */
        label[data-baseweb="checkbox"]:has(input:not(:checked)) > span:first-child,
        label[data-baseweb="radio"]:has(input:not(:checked)) > div:first-child {{
            border: 1.5px solid #94A3B8 !important;
        }}

        /* 侧边栏导航项柔和悬停 */
        section[data-testid="stSidebar"] label[data-baseweb="radio"] {{
            border-radius: 8px;
            padding: 5px 10px;
            transition: background-color 0.14s ease;
        }}
        section[data-testid="stSidebar"] label[data-baseweb="radio"]:hover {{
            background-color: {accent_soft};
        }}

        /* 页面顶部学习工作台横幅 */
        .cs-hero {{
            background: {hero_bg};
            border: 1px solid {hero_border};
            border-left: 4px solid {accent};
            border-radius: 10px;
            padding: 16px 20px;
            margin-bottom: 14px;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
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
            color: #0F172A;
            margin: 0 0 4px 0;
        }}
        .cs-sub {{
            font-size: 13px;
            color: #475569;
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
            border: 1px solid #CBD5E1;
            background: #FFFFFF;
            color: #334155;
        }}
        .cs-pill-primary {{
            border-color: {accent_border};
            background: {accent_soft};
            color: {accent_text};
            font-weight: 600;
        }}

        /* 侧边栏简洁品牌块 */
        .cs-brand {{
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-top: 3px solid {accent};
            border-radius: 10px;
            padding: 12px 14px;
            margin-bottom: 12px;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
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
            color: #0F172A;
            line-height: 1.2;
        }}
        .cs-brand-tag {{
            font-size: 12px;
            color: #475569;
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
        "gitee": ":red-badge[:material/code: Gitee 开源]",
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
    """渲染清爽紧凑的现代学术工作台页面顶栏。"""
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
