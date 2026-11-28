# -*- coding: utf-8 -*-
"""
工科多源学习资源与动态规划助手 —— Streamlit 主入口（赵殷昊维护）。
阶段二页面骨架：完成侧边栏导航、5 大核心页面路由及契约模拟数据初始化。
"""

import streamlit as st

from services.mock_provider import (
    get_demo_subjects_zyh,
    get_mock_nodes_zyh,
    get_mock_plan_zyh,
    get_mock_quiz_history_zyh,
    get_mock_resources_zyh,
)
from ui.dashboard import render_dashboard_page_zyh
from ui.export_view import render_export_settings_page_zyh
from ui.planner_view import render_planner_page_zyh
from ui.quiz_view import render_quiz_page_zyh
from ui.resources_view import render_resources_page_zyh
from ui.styles import inject_custom_css_zyh


def init_session_state_zyh() -> None:
    """初始化阶段二界面所需的会话级模拟数据，避免页面切换丢失状态。"""
    subjects = get_demo_subjects_zyh()
    if "daily_hours" not in st.session_state:
        st.session_state["daily_hours"] = 2.0
    if "mock_nodes" not in st.session_state:
        st.session_state["mock_nodes"] = {s: get_mock_nodes_zyh(s) for s in subjects}
    if "mock_resources" not in st.session_state:
        st.session_state["mock_resources"] = {s: get_mock_resources_zyh(subject=s) for s in subjects}
    if "mock_tasks" not in st.session_state:
        st.session_state["mock_tasks"] = {
            s: get_mock_plan_zyh(s, st.session_state["daily_hours"]) for s in subjects
        }
    if "mock_quiz_history" not in st.session_state:
        st.session_state["mock_quiz_history"] = {s: get_mock_quiz_history_zyh(s) for s in subjects}


def render_sidebar_zyh() -> tuple[str, str]:
    """渲染左侧导航栏并返回当前选择的学科与页面名称。"""
    with st.sidebar:
        st.title("CS-Planner")
        st.caption("工科多源学习资源与动态规划助手")
        st.divider()

        subjects = get_demo_subjects_zyh()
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
        st.caption("运行模式：阶段二前端骨架（Mock 数据）")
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
    init_session_state_zyh()
    subject, page = render_sidebar_zyh()

    nodes = st.session_state["mock_nodes"].get(subject, [])
    resources = st.session_state["mock_resources"].get(subject, [])
    tasks = st.session_state["mock_tasks"].get(subject, [])
    quiz_history = st.session_state["mock_quiz_history"].get(subject, [])

    try:
        if page == "学情总览看板":
            render_dashboard_page_zyh(subject, nodes, tasks, quiz_history)
        elif page == "多源资源库":
            render_resources_page_zyh(subject, resources)
        elif page == "动态学习规划":
            render_planner_page_zyh(subject, nodes, tasks)
        elif page == "AI 刷题与错题本":
            render_quiz_page_zyh(subject, nodes, quiz_history)
        elif page == "报告导出与设置":
            render_export_settings_page_zyh(subject, nodes, tasks, quiz_history)
    except Exception as exc:
        st.error(f"页面渲染发生异常，已安全拦截：{exc}")


if __name__ == "__main__":
    main_zyh()
