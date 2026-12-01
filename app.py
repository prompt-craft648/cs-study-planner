# -*- coding: utf-8 -*-
"""
工科多源学习资源与动态规划助手 —— Streamlit 主入口（赵殷昊维护）。
采用 LN4 碳纤维暗黑 × 荧光青柠高定视觉体系，全链路接通李政 M1~M3 后端。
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


def init_session_state_zyh() -> tuple[list[str], bool]:
    """初始化后端数据库、学科列表、默认每日学时及新学科自动切换状态。"""
    ensure_backend_db_zyh()
    subjects, db_connected = load_subjects_zyh()
    if "daily_hours" not in st.session_state:
        st.session_state["daily_hours"] = 2.0

    # 新建学科后自动切换至目标学科；若当前学科已被删除则安全回落到首个学科
    pending = st.session_state.pop("pending_switch_subject", None)
    if pending and pending in subjects:
        st.session_state["sidebar_subject"] = pending
    elif st.session_state.get("sidebar_subject") not in subjects and subjects:
        st.session_state["sidebar_subject"] = subjects[0]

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
    """渲染暗黑赛号遥测风侧边栏并返回当前选择的学科与页面名称。"""
    with st.sidebar:
        render_sidebar_brand_zyh()

        subject = st.selectbox(
            "当前学习学科",
            subjects,
            key="sidebar_subject",
        )

        pages = [
            "学情总览看板",
            "多源资源库",
            "动态学习规划",
            "AI 刷题与错题本",
            "报告导出与设置",
        ]
        page = st.radio(
            "功能模块",
            pages,
            format_func=format_nav_label_zyh,
            key="sidebar_page",
        )

        st.space("medium")
        backend_map = check_backend_ready_zyh()
        all_ready = db_connected and all(backend_map.values())
        with st.container(border=True):
            if all_ready:
                st.badge("M1~M3 全链路在线", icon=":material/bolt:", color="green")
            elif db_connected:
                st.badge("SQLite 已连接", icon=":material/database:", color="blue")
            else:
                st.badge("离线 Mock 兜底", icon=":material/cloud_off:", color="orange")
            st.caption("TEAM // 赵殷昊 (_zyh) · 李政 (_lz)")
            st.caption("ENGINE // SQLite · SM-2 · ECharts")
    return subject, page


def main_zyh() -> None:
    """应用主入口函数：配置页面、注入高定视觉并实时路由至对应视图。"""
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
