# -*- coding: utf-8 -*-
"""
工科多源学习资源与动态规划助手 —— Streamlit 主入口（赵殷昊维护）。
阶段二页面骨架：完成侧边栏导航、5 大核心页面路由及契约模拟数据初始化。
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
from ui.export_view import render_export_settings_page_zyh
from ui.planner_view import render_planner_page_zyh
from ui.quiz_view import render_quiz_page_zyh
from ui.resources_view import render_resources_page_zyh
from ui.styles import inject_custom_css_zyh


def init_session_state_zyh() -> tuple[list[str], bool]:
    """初始化后端数据库、学科列表与会话级动态日程状态。"""
    ensure_backend_db_zyh()
    subjects, db_connected = load_subjects_zyh()

    if "daily_hours" not in st.session_state:
        st.session_state["daily_hours"] = 2.0
    if "mock_tasks" not in st.session_state:
        st.session_state["mock_tasks"] = {
            s: load_tasks_zyh(s, st.session_state["daily_hours"]) for s in subjects
        }
    return subjects, db_connected


def render_sidebar_zyh(subjects: list[str], db_connected: bool) -> tuple[str, str]:
    """渲染左侧导航栏并返回当前选择的学科与页面名称。"""
    with st.sidebar:
        st.title("CS-Planner")
        st.caption("工科多源学习资源与动态规划助手")
        st.divider()

        subject = st.selectbox("当前学习学科", subjects, key="sidebar_subject")

        pages = [
            "学情总览看板",
            "多源资源库",
            "动态学习规划",
            "AI 刷题与错题本",
            "报告导出与设置",
        ]
        page = st.radio("功能导航", pages, key="sidebar_page")

        st.divider()
        mode_text = "已连接真实 SQLite 数据库（M1）" if db_connected else "离线 Mock 模拟模式"
        st.caption(f"运行模式：{mode_text}")
        st.caption("成员：赵殷昊 (_zyh) · 李政 (_lz)")
    return subject, page


def main_zyh() -> None:
    """应用主入口函数：配置页面、初始化状态并路由至对应视图。"""
    st.set_page_config(
        page_title="工科多源学习资源与动态规划助手",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_custom_css_zyh()
    subjects, db_connected = init_session_state_zyh()
    subject, page = render_sidebar_zyh(subjects, db_connected)

    nodes = load_nodes_zyh(subject)
    resources = load_resources_zyh(subject=subject)
    if subject not in st.session_state["mock_tasks"]:
        st.session_state["mock_tasks"][subject] = load_tasks_zyh(
            subject, float(st.session_state.get("daily_hours", 2.0))
        )
    tasks = st.session_state["mock_tasks"].get(subject, [])
    quiz_history = load_quiz_history_zyh(subject=subject)

    try:
        if page == "学情总览看板":
            render_dashboard_page_zyh(subject, nodes, tasks, quiz_history, db_connected=db_connected)
        elif page == "多源资源库":
            render_resources_page_zyh(subject, resources, db_connected=db_connected)
        elif page == "动态学习规划":
            render_planner_page_zyh(subject, nodes, tasks)
        elif page == "AI 刷题与错题本":
            render_quiz_page_zyh(subject, nodes, quiz_history, db_connected=db_connected)
        elif page == "报告导出与设置":
            render_export_settings_page_zyh(subject, nodes, tasks, quiz_history)
    except Exception as exc:
        st.error(f"页面渲染发生异常，已安全拦截：{exc}")


if __name__ == "__main__":
    main_zyh()
