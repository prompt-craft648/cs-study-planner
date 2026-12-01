# -*- coding: utf-8 -*-
"""
统一视觉组件与状态标签辅助模块（赵殷昊维护）。
遵循 Streamlit 1.67 原生设计规范：主题配色与间距统一由 .streamlit/config.toml 驱动，
状态展示采用原生 Material Symbols 图标与语义徽章，所有自定义函数严格以 _zyh 结尾。
"""

import streamlit as st


def inject_custom_css_zyh() -> None:
    """保留兼容入口；视觉主题与页边距已迁移至 .streamlit/config.toml 原生托管。"""
    return None


def format_node_status_zyh(status: str) -> str:
    """将数据库知识点状态枚举转换为中文展示文本。"""
    mapping = {
        "mastered": "已掌握",
        "learning": "学习中",
        "weak": "薄弱待补",
        "pending": "未开始",
    }
    return mapping.get(status, status or "未知")


def format_node_badge_md_zyh(status: str) -> str:
    """返回知识点状态的 Markdown 语义彩色徽章。"""
    mapping = {
        "mastered": ":green-badge[:material/check_circle: 已掌握]",
        "learning": ":blue-badge[:material/autorenew: 学习中]",
        "weak": ":red-badge[:material/priority_high: 薄弱待补]",
        "pending": ":gray-badge[:material/schedule: 未开始]",
    }
    return mapping.get(status, f":gray-badge[{status or '未知'}]")


def format_task_type_zyh(task_type: str) -> str:
    """将日程任务类型枚举转换为中文标签。"""
    mapping = {
        "learn": "新学任务",
        "review": "遗忘复习",
        "remedial": "卡壳补弱",
    }
    return mapping.get(task_type, task_type or "任务")


def format_task_badge_md_zyh(task_type: str) -> str:
    """返回日程任务类型的 Markdown 语义彩色徽章。"""
    mapping = {
        "remedial": ":red-badge[:material/healing: 卡壳补弱]",
        "review": ":orange-badge[:material/history: 遗忘复习]",
        "learn": ":blue-badge[:material/auto_stories: 新学任务]",
    }
    return mapping.get(task_type, f":gray-badge[{task_type or '任务'}]")


def format_source_badge_md_zyh(source: str) -> str:
    """返回多源资源类型的 Markdown 语义彩色徽章。"""
    mapping = {
        "github": ":violet-badge[:material/code: GitHub]",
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
    """渲染统一的现代 SaaS 页面顶栏：图标标题、状态徽章与说明副标题。"""
    left_col, right_col = st.columns([3.5, 2], vertical_alignment="bottom")
    with left_col:
        st.header(title, icon=icon)
        st.caption(subtitle)
    with right_col:
        if badges:
            with st.container(horizontal=True, horizontal_alignment="right"):
                for label, b_icon, color in badges:
                    st.badge(label, icon=b_icon, color=color)
    st.space("small")
