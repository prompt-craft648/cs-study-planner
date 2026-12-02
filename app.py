# -*- coding: utf-8 -*-
"""
工科多源学习资源与动态规划助手 —— Streamlit 主入口（赵殷昊维护）。
采用 LN4 碳纤维暗黑 × 荧光青柠视觉体系，支持跨页快捷跳转与新学科自动切换。
"""

import streamlit as st

from services.data_bridge import (
    ensure_backend_db_zyh,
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
from ui.styles import inject_custom_css_zyh, render_sidebar_brand_zyh

NAV_PAGES = [
    "学情总览看板",
    "多源资源库",
    "动态学习规划",
    "AI 刷题与错题本",
    "报告导出与设置",
]


def init_session_state_zyh() -> tuple[list[str], bool]:
    """初始化后端数据库、学科列表、默认学时以及跨页/跨学科快捷跳转状态。"""
    ensure_backend_db_zyh()
    subjects, db_connected = load_subjects_zyh()
    if "daily_hours" not in st.session_state:
        st.session_state["daily_hours"] = 2.0

    # 处理新学科自动切换或删除后回落
    pending_subj = st.session_state.pop("pending_switch_subject", None)
    if pending_subj and pending_subj in subjects:
        st.session_state["sidebar_subject"] = pending_subj
    elif st.session_state.get("sidebar_subject") not in subjects and subjects:
        st.session_state["sidebar_subject"] = subjects[0]

    # 处理看板/错题本触发的跨页快捷跳转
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
    """渲染侧边栏学科切换、功能导航与简洁运行状态栏。"""
    with st.sidebar:
        render_sidebar_brand_zyh()

        subject = st.selectbox(
            "当前学习学科",
            subjects,
            key="sidebar_subject",
        )

        page = st.radio(
            "功能模块",
            NAV_PAGES,
            format_func=format_nav_label_zyh,
            key="sidebar_page",
        )

        st.space("medium")
        backend_map = check_backend_ready_zyh()
        all_ready = db_connected and all(backend_map.values())
        with st.container(border=True):
            if all_ready:
                st.badge("本地数据已就绪", icon=":material/check_circle:", color="green")
            elif db_connected:
                st.badge("数据库已连接", icon=":material/database:", color="blue")
            else:
                st.badge("离线演示模式", icon=":material/cloud_off:", color="orange")
            st.caption("遗忘曲线 · 动态排程 · AI 助学")
            st.caption("v1.0 · 赵殷昊 / 李政")
    return subject, page


def main_zyh() -> None:
    """应用主入口函数：配置页面、注入视觉样式并路由至对应功能页面。"""
    st.set_page_config(
        page_title="CS-Planner · 工科动态学习规划引擎",
        page_icon=":material/bolt:",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_custom_css_zyh()
    subjects, db_connected = init_session_state_zyh()
    subject, page = render_sidebar_zyh(subjects, db_connected)

    daily_hours = float(st.session_state.get("daily_hours", 2.0))
    nodes = load_nodes_zyh(subject)
    resources = load_resources_zyh(subject=subject)
    tasks = load_tasks_zyh(subject, daily_hours=daily_hours)
    quiz_history = load_quiz_history_zyh(subject=subject)

    try:
        if page == "学情总览看板":
            render_dashboard_page_zyh(subject, nodes, tasks, quiz_history, db_connected=db_connected)
        elif page == "多源资源库":
            render_resources_page_zyh(subject, resources, db_connected=db_connected)
        elif page == "动态学习规划":
            render_planner_page_zyh(subject, nodes, tasks, all_subjects=subjects)
        elif page == "AI 刷题与错题本":
            render_quiz_page_zyh(subject, nodes, quiz_history, db_connected=db_connected)
        elif page == "报告导出与设置":
            render_export_settings_page_zyh(subject, nodes, tasks, quiz_history)
    except Exception as exc:
        st.error(f"页面渲染发生异常，已安全拦截：{exc}", icon=":material/error:")


if __name__ == "__main__":
    main_zyh()
