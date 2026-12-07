# -*- coding: utf-8 -*-
"""
工科多源学习资源与动态规划助手 —— Streamlit 主入口（赵殷昊维护）。
采用浅/深双模现代学术工作台体系、单次冷启动初始化、按页按需加载与侧边栏实时进度反馈。
"""

import os
import streamlit as st

from services.data_bridge import (
    DEFAULT_DB_PATH,
    ensure_backend_db_zyh,
    load_global_due_reviews_zyh,
    load_global_study_stats_zyh,
    load_nodes_zyh,
    load_quiz_history_zyh,
    load_resources_zyh,
    load_subjects_zyh,
    load_tasks_zyh,
)
from ui.dashboard import render_dashboard_page_zyh
from ui.export_view import check_backend_ready_zyh, render_export_settings_page_zyh
from ui.planner_view import render_planner_page_zyh
from ui.quiz_view import render_quiz_page_zyh
from ui.resources_view import render_resources_page_zyh
from ui.styles import (
    DEFAULT_THEME_PRESET,
    format_theme_preset_label_zyh,
    format_theme_short_label_zyh,
    get_theme_preset_names_zyh,
    inject_custom_css_zyh,
    render_sidebar_brand_zyh,
    render_sidebar_footer_zyh,
    render_sidebar_section_label_zyh,
    render_sidebar_stats_zyh,
)

NAV_PAGES = [
    "学情总览看板",
    "多源资源库",
    "动态学习规划",
    "AI 刷题与错题本",
    "报告导出与设置",
]


def init_session_state_zyh() -> tuple[list[str], bool]:
    """按需冷启动初始化数据库，仅首次或删库后建表；同时处理跨页/跨学科跳转状态。"""
    if not st.session_state.get("db_bootstrapped") or not os.path.exists(DEFAULT_DB_PATH):
        ensure_backend_db_zyh()
        st.session_state["db_bootstrapped"] = True

    subjects, db_connected = load_subjects_zyh()
    if "daily_hours" not in st.session_state:
        st.session_state["daily_hours"] = 2.0

    pending_subj = st.session_state.pop("pending_switch_subject", None)
    if pending_subj and pending_subj in subjects:
        st.session_state["sidebar_subject"] = pending_subj
    elif "sidebar_subject" in st.session_state and st.session_state["sidebar_subject"] not in subjects and subjects:
        st.session_state["sidebar_subject"] = subjects[0]

    pending_page = st.session_state.pop("pending_switch_page", None)
    if pending_page and pending_page in NAV_PAGES:
        st.session_state["sidebar_page"] = pending_page

    return subjects, db_connected


def format_nav_label_zyh(page_key: str) -> str:
    """为左侧导航栏页面项添加 Material Symbols 图标。"""
    icons = {
        "学情总览看板": ":material/dashboard: 学情总览看板",
        "多源资源库": ":material/explore: 多源资源库",
        "动态学习规划": ":material/calendar_month: 动态学习规划",
        "AI 刷题与错题本": ":material/quiz: AI 刷题与错题本",
        "报告导出与设置": ":material/tune: 报告导出与设置",
    }
    return icons.get(page_key, page_key)


def render_sidebar_zyh(subjects: list[str], db_connected: bool) -> tuple[str, str]:
    """渲染侧边栏品牌、学科切换、迷你进度条、胶囊导航、一键色调切换与极简状态底栏。"""
    with st.sidebar:
        render_sidebar_brand_zyh()

        render_sidebar_section_label_zyh("当前学习学科")
        subject = st.selectbox(
            "当前学习学科",
            subjects,
            index=0,
            label_visibility="collapsed",
            key="sidebar_subject",
            bind="query-params",
        )
        subject = str(subject or subjects[0])

        # 基于缓存的学科迷你掌握进度与全站学习概览（0.01ms 内存命中）
        subj_nodes = load_nodes_zyh(subject)
        total_n = len(subj_nodes)
        mastered_n = sum(1 for n in subj_nodes if n.get("status") == "mastered")
        pct = mastered_n / total_n if total_n else 0.0
        st.progress(pct, text=f"已掌握 {mastered_n}/{total_n} 个知识点（{int(pct * 100)}%）")

        g_stats = load_global_study_stats_zyh()
        g_due = load_global_due_reviews_zyh() if db_connected else []
        render_sidebar_stats_zyh(
            due_count=len(g_due),
            streak_days=int(g_stats.get("streak_days", 0)),
            mastered_total=int(g_stats.get("total_mastered", mastered_n)),
            total_nodes=int(g_stats.get("total_nodes", total_n)),
        )

        render_sidebar_section_label_zyh("工作台导航")
        page = st.radio(
            "功能模块",
            NAV_PAGES,
            index=0,
            format_func=format_nav_label_zyh,
            label_visibility="collapsed",
            key="sidebar_page",
            bind="query-params",
        )
        page = str(page or NAV_PAGES[0])

        render_sidebar_section_label_zyh("护眼色调")
        chosen_theme = st.segmented_control(
            "界面色调",
            options=get_theme_preset_names_zyh(),
            default=DEFAULT_THEME_PRESET,
            format_func=format_theme_short_label_zyh,
            required=True,
            wrap=False,
            width="stretch",
            label_visibility="collapsed",
            key="ui_theme_preset",
            bind="query-params",
        )
        st.caption(f"当前：{format_theme_preset_label_zyh(str(chosen_theme or DEFAULT_THEME_PRESET))}")

        backend_map = check_backend_ready_zyh()
        all_ready = db_connected and all(backend_map.values())
        render_sidebar_footer_zyh(all_ready=all_ready, db_connected=db_connected)
    return subject, page


def main_zyh() -> None:
    """应用主入口函数：按当前激活页面按需加载数据，消除冗余跨表查询。"""
    st.set_page_config(
        page_title="CS-Planner · 工科动态学习规划助手",
        page_icon=":material/school:",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    subjects, db_connected = init_session_state_zyh()
    subject, page = render_sidebar_zyh(subjects, db_connected)
    # 在侧边栏读取 ui_theme_preset 后再注入样式，确保切换色调当次即时生效无延迟
    inject_custom_css_zyh()
    daily_hours = float(st.session_state.get("daily_hours", 2.0))

    try:
        if page == "学情总览看板":
            nodes = load_nodes_zyh(subject)
            tasks = load_tasks_zyh(subject, daily_hours=daily_hours)
            quiz_history = load_quiz_history_zyh(subject=subject)
            render_dashboard_page_zyh(subject, nodes, tasks, quiz_history, db_connected=db_connected)
        elif page == "多源资源库":
            resources = load_resources_zyh(subject=subject)
            render_resources_page_zyh(subject, resources, db_connected=db_connected)
        elif page == "动态学习规划":
            nodes = load_nodes_zyh(subject)
            tasks = load_tasks_zyh(subject, daily_hours=daily_hours)
            render_planner_page_zyh(subject, nodes, tasks, all_subjects=subjects)
        elif page == "AI 刷题与错题本":
            nodes = load_nodes_zyh(subject)
            quiz_history = load_quiz_history_zyh(subject=subject)
            render_quiz_page_zyh(subject, nodes, quiz_history, db_connected=db_connected)
        elif page == "报告导出与设置":
            nodes = load_nodes_zyh(subject)
            tasks = load_tasks_zyh(subject, daily_hours=daily_hours)
            quiz_history = load_quiz_history_zyh(subject=subject)
            render_export_settings_page_zyh(subject, nodes, tasks, quiz_history)
    except Exception as exc:
        st.error(f"页面渲染发生异常，已安全拦截：{exc}", icon=":material/error:")


if __name__ == "__main__":
    main_zyh()
