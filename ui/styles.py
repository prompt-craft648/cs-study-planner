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
        "accent_grad": "linear-gradient(135deg, #3B82F6 0%, #1D4ED8 100%)",
        "accent_glow": "rgba(37, 99, 235, 0.22)",
        "accent_soft": "#EFF6FF",
        "accent_border": "#BFDBFE",
        "accent_text": "#1D4ED8",
        "app_bg": "#F7F9FC",
        "sidebar_bg": "#F1F5FA",
        "hero_bg": "radial-gradient(circle at 92% 14%, rgba(59, 130, 246, 0.14) 0%, rgba(239, 246, 255, 0.45) 42%, #FFFFFF 100%)",
        "hero_border": "#DBEAFE",
        "chart_lines": ["#2563EB", "#DC2626", "#059669", "#D97706", "#7C3AED"],
        "dag_learning": ("#EFF6FF", "#1D4ED8", "#2563EB"),
    },
    "森系墨绿": {
        "label": "森系墨绿（护眼专注）",
        "accent": "#059669",
        "accent_hover": "#047857",
        "accent_grad": "linear-gradient(135deg, #10B981 0%, #047857 100%)",
        "accent_glow": "rgba(5, 150, 105, 0.22)",
        "accent_soft": "#ECFDF5",
        "accent_border": "#A7F3D0",
        "accent_text": "#047857",
        "app_bg": "#F4FAF7",
        "sidebar_bg": "#EAF4EF",
        "hero_bg": "radial-gradient(circle at 92% 14%, rgba(16, 185, 129, 0.14) 0%, rgba(236, 253, 245, 0.5) 42%, #FFFFFF 100%)",
        "hero_border": "#D1FAE5",
        "chart_lines": ["#059669", "#DC2626", "#0284C7", "#D97706", "#7C3AED"],
        "dag_learning": ("#ECFDF5", "#047857", "#059669"),
    },
    "暖纸书卷": {
        "label": "暖纸书卷（温和阅读）",
        "accent": "#C2410C",
        "accent_hover": "#9A3412",
        "accent_grad": "linear-gradient(135deg, #EA580C 0%, #9A3412 100%)",
        "accent_glow": "rgba(194, 65, 12, 0.22)",
        "accent_soft": "#FFF7ED",
        "accent_border": "#FED7AA",
        "accent_text": "#9A3412",
        "app_bg": "#FCFBF7",
        "sidebar_bg": "#F6F1E8",
        "hero_bg": "radial-gradient(circle at 92% 14%, rgba(234, 88, 12, 0.13) 0%, rgba(255, 247, 237, 0.55) 44%, #FFFFFF 100%)",
        "hero_border": "#FFEDD5",
        "chart_lines": ["#C2410C", "#059669", "#2563EB", "#D97706", "#7C3AED"],
        "dag_learning": ("#FFF7ED", "#9A3412", "#C2410C"),
    },
    "极简紫韵": {
        "label": "极简紫韵（现代极客）",
        "accent": "#6D28D9",
        "accent_hover": "#5B21B6",
        "accent_grad": "linear-gradient(135deg, #8B5CF6 0%, #5B21B6 100%)",
        "accent_glow": "rgba(109, 40, 217, 0.22)",
        "accent_soft": "#F5F3FF",
        "accent_border": "#DDD6FE",
        "accent_text": "#5B21B6",
        "app_bg": "#FAF9FF",
        "sidebar_bg": "#F2EFFB",
        "hero_bg": "radial-gradient(circle at 92% 14%, rgba(139, 92, 246, 0.14) 0%, rgba(245, 243, 255, 0.52) 42%, #FFFFFF 100%)",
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


def format_theme_short_label_zyh(preset_key: str) -> str:
    """将色调方案键名精简为 2 字胶囊标签，确保侧边栏四色调单行齐整排布不折行。"""
    short_map = {
        "晴空钴蓝": "钴蓝",
        "森系墨绿": "墨绿",
        "暖纸书卷": "暖纸",
        "极简紫韵": "紫韵",
    }
    return short_map.get(preset_key, preset_key[:2])


def get_active_theme_zyh() -> dict[str, Any]:
    """读取当前会话选中的界面色调配置字典，默认返回晴空钴蓝。"""
    try:
        chosen = st.session_state.get("ui_theme_preset", DEFAULT_THEME_PRESET)
    except Exception:
        chosen = DEFAULT_THEME_PRESET
    return THEME_PRESETS.get(str(chosen), THEME_PRESETS[DEFAULT_THEME_PRESET])


def inject_custom_css_zyh() -> None:
    """根据当前所选色调注入现代学术工作台高质感样式、侧边栏胶囊导航与顺滑微动效。"""
    t = get_active_theme_zyh()
    accent = t["accent"]
    accent_hover = t["accent_hover"]
    accent_grad = t["accent_grad"]
    accent_glow = t["accent_glow"]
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
        @keyframes csFadeSlide {{
            from {{ opacity: 0; transform: translateY(5px); }}
            to {{ opacity: 1; transform: translateY(0); }}
        }}

        /* 精致自定义细滚动条 */
        ::-webkit-scrollbar {{
            width: 6px;
            height: 6px;
        }}
        ::-webkit-scrollbar-track {{
            background: transparent;
        }}
        ::-webkit-scrollbar-thumb {{
            background: rgba(100, 116, 139, 0.25);
            border-radius: 999px;
        }}
        ::-webkit-scrollbar-thumb:hover {{
            background: rgba(100, 116, 139, 0.45);
        }}

        /* 画布与侧边栏色调同步 */
        .stApp {{
            background-color: {app_bg};
        }}
        section[data-testid="stSidebar"] {{
            background-color: {sidebar_bg};
            border-right: 1px solid rgba(15, 23, 42, 0.06);
        }}

        /* 主按钮：渐变质感 + 主题光晕 + 触感按压反馈（仅限可用态） */
        button[kind="primary"]:not(:disabled),
        button[data-testid="stBaseButton-primary"]:not(:disabled),
        button[data-testid="stBaseButton-primaryFormSubmit"]:not(:disabled) {{
            background: {accent_grad} !important;
            border-color: {accent} !important;
            color: #FFFFFF !important;
            font-weight: 600 !important;
            box-shadow: 0 2px 8px -2px {accent_glow} !important;
            transition: transform 0.15s cubic-bezier(0.22, 1, 0.36, 1),
                        box-shadow 0.16s ease,
                        filter 0.15s ease !important;
        }}
        button[kind="primary"]:not(:disabled):hover,
        button[data-testid="stBaseButton-primary"]:not(:disabled):hover,
        button[data-testid="stBaseButton-primaryFormSubmit"]:not(:disabled):hover {{
            filter: brightness(0.95);
            box-shadow: 0 6px 16px -3px {accent_glow} !important;
            transform: translateY(-1px);
        }}
        button[kind="primary"]:not(:disabled):active,
        button[data-testid="stBaseButton-primary"]:not(:disabled):active,
        button[data-testid="stBaseButton-primaryFormSubmit"]:not(:disabled):active {{
            transform: scale(0.985) translateY(0) !important;
        }}
        button[kind="primary"]:not(:disabled) p,
        button[data-testid="stBaseButton-primary"]:not(:disabled) p,
        button[data-testid="stBaseButton-primaryFormSubmit"]:not(:disabled) p,
        button[kind="primary"]:not(:disabled) span,
        button[data-testid="stBaseButton-primary"]:not(:disabled) span,
        button[data-testid="stBaseButton-primaryFormSubmit"]:not(:disabled) span {{
            color: #FFFFFF !important;
        }}

        /* 次级按钮与链接按钮悬停呼应 */
        button[kind="secondary"]:not(:disabled),
        button[data-testid="stBaseButton-secondary"]:not(:disabled),
        a[data-testid="stBaseLinkButton-secondary"] {{
            background-color: #FFFFFF !important;
            transition: background-color 0.15s ease, border-color 0.15s ease,
                        color 0.15s ease, transform 0.15s ease !important;
        }}
        button[kind="secondary"]:not(:disabled):hover,
        button[data-testid="stBaseButton-secondary"]:not(:disabled):hover,
        a[data-testid="stBaseLinkButton-secondary"]:hover {{
            border-color: {accent} !important;
            color: {accent_text} !important;
            background-color: {accent_soft} !important;
            transform: translateY(-0.5px);
        }}

        /* 卡片双层微阴影与柔顺悬停层级 */
        div[data-testid="stVerticalBlockBorderWrapper"] {{
            background-color: #FFFFFF;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04),
                        0 4px 12px -4px rgba(15, 23, 42, 0.03);
            transition: border-color 0.18s ease, box-shadow 0.2s ease, transform 0.18s ease;
        }}
        div[data-testid="stVerticalBlockBorderWrapper"]:hover {{
            border-color: {accent_border} !important;
            box-shadow: 0 2px 6px rgba(15, 23, 42, 0.05),
                        0 8px 20px -6px rgba(15, 23, 42, 0.06);
        }}

        /* KPI 指标卡均衡柔和层次 */
        div[data-testid="stMetric"] {{
            background-color: #FFFFFF;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04),
                        0 4px 12px -4px rgba(15, 23, 42, 0.03);
            transition: border-color 0.18s ease, box-shadow 0.2s ease, transform 0.18s ease;
        }}
        div[data-testid="stMetric"]:hover {{
            border-color: {accent_border} !important;
            transform: translateY(-1px);
            box-shadow: 0 4px 14px -4px {accent_glow};
        }}

        /* 折叠面板清爽纯白表头 */
        details[data-testid="stExpander"] {{
            background-color: #FFFFFF;
            border-radius: 12px !important;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
            transition: border-color 0.16s ease, box-shadow 0.16s ease;
        }}
        details[data-testid="stExpander"]:hover {{
            border-color: {accent_border} !important;
        }}

        /* 分段控制器选中态与当前色调同步 */
        button[data-testid="stBaseButton-segmented_controlActive"],
        button[data-testid="stBaseButton-pillsActive"] {{
            background-color: {accent_soft} !important;
            border-color: {accent} !important;
            color: {accent_text} !important;
            font-weight: 600 !important;
        }}
        button[data-testid="stBaseButton-segmented_controlActive"] p,
        button[data-testid="stBaseButton-pillsActive"] p,
        button[data-testid="stBaseButton-segmented_controlActive"] span,
        button[data-testid="stBaseButton-pillsActive"] span {{
            color: {accent_text} !important;
        }}

        /* 输入框聚焦柔和光晕 */
        div[data-baseweb="input"]:focus-within,
        div[data-baseweb="base-input"]:focus-within,
        div[data-baseweb="select"] > div:focus-within {{
            border-color: {accent} !important;
            box-shadow: 0 0 0 3px {accent_soft} !important;
        }}

        /* 禁用按钮清晰置灰 */
        button:disabled {{
            opacity: 0.45 !important;
            cursor: not-allowed !important;
        }}

        /* 主区复选框清晰度 + 刷题单选卡式交互高亮 */
        section[data-testid="stMain"] label[data-baseweb="checkbox"]:has(input:not(:checked)) > span:first-child,
        section[data-testid="stMain"] label[data-baseweb="radio"]:has(input:not(:checked)) > div:first-child {{
            border: 1.5px solid #94A3B8 !important;
        }}
        section[data-testid="stMain"] div[role="radiogroup"] {{
            gap: 6px;
        }}
        section[data-testid="stMain"] div[role="radiogroup"] label[data-baseweb="radio"] {{
            padding: 9px 14px;
            border-radius: 10px;
            border: 1px solid #E2E8F0;
            background-color: #FAFBFC;
            width: 100%;
            cursor: pointer;
            transition: background-color 0.14s ease, border-color 0.14s ease, transform 0.14s ease;
        }}
        section[data-testid="stMain"] div[role="radiogroup"] label[data-baseweb="radio"]:hover {{
            background-color: {accent_soft};
            border-color: {accent_border};
        }}
        section[data-testid="stMain"] div[role="radiogroup"] label[data-baseweb="radio"]:has(input:checked) {{
            background-color: {accent_soft};
            border-color: {accent};
            box-shadow: 0 1px 4px -1px {accent_glow};
        }}

        /* 侧边栏 Linear/Notion 风格胶囊导航（隐藏传统圆点，突出当前高亮） */
        section[data-testid="stSidebar"] div[role="radiogroup"] {{
            gap: 4px;
        }}
        section[data-testid="stSidebar"] div[role="radiogroup"] label[data-baseweb="radio"] {{
            border-radius: 9px;
            padding: 8px 12px;
            margin: 0 !important;
            width: 100%;
            border: 1px solid transparent;
            cursor: pointer;
            transition: background-color 0.15s ease, color 0.15s ease, border-color 0.15s ease;
        }}
        section[data-testid="stSidebar"] div[role="radiogroup"] label[data-baseweb="radio"] > div:first-child {{
            display: none !important;
        }}
        section[data-testid="stSidebar"] div[role="radiogroup"] label[data-baseweb="radio"] > div:last-child {{
            padding-left: 0 !important;
        }}
        section[data-testid="stSidebar"] div[role="radiogroup"] label[data-baseweb="radio"]:hover {{
            background-color: rgba(255, 255, 255, 0.8);
            border-color: rgba(15, 23, 42, 0.06);
        }}
        section[data-testid="stSidebar"] div[role="radiogroup"] label[data-baseweb="radio"]:has(input:checked) {{
            background-color: #FFFFFF;
            border-color: {accent_border};
            box-shadow: inset 3px 0 0 {accent}, 0 1px 3px rgba(15, 23, 42, 0.06);
        }}
        section[data-testid="stSidebar"] div[role="radiogroup"] label[data-baseweb="radio"]:has(input:checked) p,
        section[data-testid="stSidebar"] div[role="radiogroup"] label[data-baseweb="radio"]:has(input:checked) span {{
            color: {accent_text} !important;
            font-weight: 600 !important;
        }}

        /* 侧边栏精致微标题 */
        .cs-side-label {{
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 0.08em;
            color: #64748B;
            text-transform: uppercase;
            margin: 14px 0 6px 2px;
        }}

        /* 侧边栏品牌徽标块 */
        .cs-brand {{
            display: flex;
            align-items: center;
            gap: 11px;
            background: #FFFFFF;
            border: 1px solid rgba(15, 23, 42, 0.07);
            border-radius: 12px;
            padding: 11px 13px;
            margin-bottom: 10px;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
        }}
        .cs-brand-mark {{
            width: 36px;
            height: 36px;
            border-radius: 10px;
            background: {accent_grad};
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
            box-shadow: 0 4px 10px -2px {accent_glow};
        }}
        .cs-brand-name {{
            font-family: 'Segoe UI', 'Microsoft YaHei', sans-serif;
            font-size: 16px;
            font-weight: 800;
            letter-spacing: -0.01em;
            color: #0F172A;
            line-height: 1.15;
        }}
        .cs-brand-tag {{
            font-size: 11px;
            color: #64748B;
            margin-top: 2px;
        }}

        /* 侧边栏极简状态底栏 */
        .cs-side-footer {{
            margin-top: 14px;
            padding: 10px 12px;
            border-radius: 10px;
            background: rgba(255, 255, 255, 0.78);
            border: 1px solid rgba(15, 23, 42, 0.06);
        }}
        .cs-status-row {{
            display: flex;
            align-items: center;
            gap: 7px;
            font-size: 12px;
            font-weight: 600;
            color: #0F172A;
        }}
        .cs-status-dot {{
            width: 8px;
            height: 8px;
            border-radius: 999px;
            display: inline-block;
            flex-shrink: 0;
        }}
        .cs-side-meta {{
            font-size: 11px;
            color: #64748B;
            margin-top: 4px;
        }}

        /* 页面顶部柔光渐变横幅 */
        .cs-hero {{
            background: {hero_bg};
            border: 1px solid {hero_border};
            border-radius: 14px;
            padding: 16px 22px;
            margin-bottom: 14px;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03),
                        0 6px 18px -8px {accent_glow};
            animation: csFadeSlide 0.22s cubic-bezier(0.16, 1, 0.3, 1);
        }}
        .cs-hero-inner {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 14px;
            flex-wrap: wrap;
        }}
        .cs-kicker {{
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 0.08em;
            color: {accent};
            margin-bottom: 4px;
        }}
        .cs-title {{
            font-family: 'Segoe UI', 'Microsoft YaHei', 'PingFang SC', sans-serif;
            font-size: 22px;
            font-weight: 800;
            letter-spacing: -0.02em;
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
            display: inline-flex;
            align-items: center;
            gap: 6px;
            font-size: 12px;
            font-weight: 500;
            padding: 5px 11px;
            border-radius: 999px;
            border: 1px solid rgba(15, 23, 42, 0.09);
            background: rgba(255, 255, 255, 0.88);
            color: #334155;
            backdrop-filter: blur(4px);
        }}
        .cs-pill-primary {{
            border-color: {accent_border};
            background: {accent_soft};
            color: {accent_text};
            font-weight: 600;
        }}
        .cs-pill-dot {{
            width: 6px;
            height: 6px;
            border-radius: 999px;
            background: {accent};
            display: inline-block;
        }}

        /* 侧边栏轻量全站学习成就微统计 */
        .cs-side-stats {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 6px;
            margin-top: 8px;
        }}
        .cs-side-stat-box {{
            background: rgba(255, 255, 255, 0.85);
            border: 1px solid rgba(15, 23, 42, 0.06);
            border-radius: 9px;
            padding: 7px 9px;
        }}
        .cs-side-stat-val {{
            font-size: 14px;
            font-weight: 800;
            color: #0F172A;
            line-height: 1.2;
        }}
        .cs-side-stat-lbl {{
            font-size: 10.5px;
            color: #64748B;
            margin-top: 2px;
        }}

        /* 主动回忆闪卡卡片表面（与当前护眼主题同步） */
        .cs-flashcard {{
            background: {hero_bg};
            border: 1.5px solid {accent_border};
            border-radius: 16px;
            padding: 26px 28px;
            margin: 8px 0 12px 0;
            box-shadow: 0 4px 18px -6px {accent_glow}, 0 1px 3px rgba(15, 23, 42, 0.05);
            animation: csFadeSlide 0.2s cubic-bezier(0.16, 1, 0.3, 1);
        }}
        .cs-flashcard-tag {{
            display: inline-flex;
            align-items: center;
            gap: 6px;
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 0.06em;
            color: {accent_text};
            background: {accent_soft};
            border: 1px solid {accent_border};
            padding: 3px 10px;
            border-radius: 999px;
            margin-bottom: 12px;
        }}
        .cs-flashcard-title {{
            font-family: 'Segoe UI', 'Microsoft YaHei', sans-serif;
            font-size: 20px;
            font-weight: 800;
            color: #0F172A;
            margin: 0 0 8px 0;
            line-height: 1.35;
        }}
        .cs-flashcard-body {{
            font-size: 14px;
            color: #334155;
            line-height: 1.65;
            margin: 0;
        }}

        /* AI 教练对话气泡柔和层次 */
        div[data-testid="stChatMessage"] {{
            background-color: #FFFFFF;
            border: 1px solid rgba(15, 23, 42, 0.07);
            border-radius: 12px;
            padding: 12px 14px;
            margin-bottom: 8px;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        }}
        </style>
        """
    )


def render_sidebar_brand_zyh() -> None:
    """渲染侧边栏顶部几何矢量图标学术品牌卡。"""
    st.html(
        """
        <div class="cs-brand">
            <div class="cs-brand-mark" aria-hidden="true">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                    <path d="M12 3L2 8.5L12 14L22 8.5L12 3Z" stroke="#FFFFFF" stroke-width="2" stroke-linejoin="round"/>
                    <path d="M6 11V16.5C6 18.2 8.7 19.8 12 19.8C15.3 19.8 18 18.2 18 16.5V11" stroke="#FFFFFF" stroke-width="2" stroke-linecap="round"/>
                    <circle cx="20" cy="14" r="1.5" fill="#FFFFFF"/>
                </svg>
            </div>
            <div>
                <div class="cs-brand-name">CS-Planner</div>
                <div class="cs-brand-tag">工科动态学习工作台</div>
            </div>
        </div>
        """
    )


def render_sidebar_section_label_zyh(text: str) -> None:
    """渲染侧边栏轻量分组标题，替代视觉沉重的分割线。"""
    st.html(f'<div class="cs-side-label">{escape(text)}</div>')


def render_sidebar_footer_zyh(all_ready: bool, db_connected: bool) -> None:
    """渲染侧边栏底部极简引擎运行状态卡。"""
    if all_ready:
        dot_color = "#10B981"
        status_txt = "本地数据与引擎就绪"
    elif db_connected:
        dot_color = "#2563EB"
        status_txt = "本地数据库已连接"
    else:
        dot_color = "#F59E0B"
        status_txt = "离线演示模式"

    st.html(
        f"""
        <div class="cs-side-footer">
            <div class="cs-status-row">
                <span class="cs-status-dot" style="background:{dot_color};box-shadow:0 0 0 3px {dot_color}26;"></span>
                <span>{escape(status_txt)}</span>
            </div>
            <div class="cs-side-meta">遗忘曲线 · 拓扑排程 · AI 助学</div>
            <div class="cs-side-meta">v1.2 · 赵殷昊 / 李政</div>
        </div>
        """
    )


def render_sidebar_stats_zyh(
    due_count: int, streak_days: int, mastered_total: int, total_nodes: int
) -> None:
    """渲染侧边栏紧凑双格学习概览（全站待复习预警与全站掌握进度/连续活跃）。"""
    due_color = "#DC2626" if due_count > 0 else "#059669"
    due_label = "全站待复习" if due_count > 0 else "记忆状态健康"
    streak_txt = f"{streak_days} 天" if streak_days > 0 else f"{mastered_total}/{total_nodes}"
    streak_lbl = "连续活跃学习" if streak_days > 0 else "全站已掌握"
    st.html(
        f"""
        <div class="cs-side-stats">
            <div class="cs-side-stat-box">
                <div class="cs-side-stat-val" style="color:{due_color};">{int(due_count)} 项</div>
                <div class="cs-side-stat-lbl">{escape(due_label)}</div>
            </div>
            <div class="cs-side-stat-box">
                <div class="cs-side-stat-val">{escape(streak_txt)}</div>
                <div class="cs-side-stat-lbl">{escape(streak_lbl)}</div>
            </div>
        </div>
        """
    )


def render_flashcard_surface_zyh(
    kicker: str, title: str, body: str, meta: str = ""
) -> None:
    """渲染主动回忆闪卡正/反面高质感视觉卡面，自动跟随当前护眼主题。"""
    meta_html = f'<div style="font-size:12px;color:#64748B;margin-top:12px;">{escape(meta)}</div>' if meta else ""
    st.html(
        f"""
        <div class="cs-flashcard">
            <div class="cs-flashcard-tag">{escape(kicker)}</div>
            <div class="cs-flashcard-title">{escape(title)}</div>
            <p class="cs-flashcard-body">{escape(body)}</p>
            {meta_html}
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
            dot_html = '<span class="cs-pill-dot"></span>' if idx == 0 else ""
            parts.append(f'<span class="{cls}">{dot_html}{escape(label)}</span>')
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
