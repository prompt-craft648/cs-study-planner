# -*- coding: utf-8 -*-
"""
动态学习规划页面（赵殷昊维护）。
演示前置依赖排程、每日可用学时调整、三种动态重排场景预览与任务打卡。
"""

from datetime import date, timedelta
from typing import Any
import streamlit as st

from services.mock_provider import get_mock_plan_zyh
from ui.styles import format_task_type_zyh


def render_planner_page_zyh(
    subject: str, nodes: list[dict[str, Any]], tasks: list[dict[str, Any]]
) -> None:
    """渲染动态学习规划与重排交互页面。"""
    st.subheader(f"动态学习规划器 · {subject}")
    st.caption("结合知识点前置依赖与遗忘曲线动态排程，支持学霸加速、卡壳补弱与逾期平滑重排。")

    ctrl_l, ctrl_r = st.columns([2, 3])
    with ctrl_l:
        daily_hours = st.slider(
            "每日可投入学习时长（小时）",
            min_value=0.5,
            max_value=6.0,
            value=float(st.session_state.get("daily_hours", 2.0)),
            step=0.5,
            key="planner_hours_slider",
        )
        st.session_state["daily_hours"] = daily_hours

    with ctrl_r:
        st.markdown("**模拟动态重排触发器（阶段四对接真实 `replan_dynamic_lz`）**")
        b1, b2, b3 = st.columns(3)
        if b1.button("按当前学时重排", use_container_width=True):
            st.session_state["mock_tasks"][subject] = get_mock_plan_zyh(subject, daily_hours)
            st.success(f"已按每天 {daily_hours} 小时平滑重新分配后续日程！")
        if b2.button("模拟卡壳补弱", use_container_width=True):
            today_str = (date.today() + timedelta(days=1)).isoformat()
            weak_candidates = [n for n in nodes if n.get("status") != "mastered"]
            target_name = weak_candidates[0]["name"] if weak_candidates else "核心前置基础"
            remedial_task = {
                "id": 900 + len(tasks),
                "subject": subject,
                "node_id": weak_candidates[0]["id"] if weak_candidates else 0,
                "node_name": target_name,
                "plan_date": today_str,
                "task_type": "remedial",
                "allocated_hours": min(1.5, daily_hours),
                "priority": 1,
                "completed": 0,
                "reason": "模拟自测低于 60%：自动暂停高阶依赖章节，次日插入前置补弱任务",
            }
            st.session_state["mock_tasks"][subject] = [remedial_task] + tasks
            st.warning(f"已触发卡壳补弱：次日（{today_str}）已置顶插入【{target_name}】补弱任务。")
        if b3.button("模拟学霸加速", use_container_width=True):
            remaining = [t for t in tasks if t.get("task_type") != "remedial"]
            st.session_state["mock_tasks"][subject] = remaining
            st.info("模拟高分精通：已释放前置补弱学时，提前解锁后续高阶学习任务。")

    st.divider()
    current_tasks = st.session_state["mock_tasks"].get(subject, tasks)
    if not current_tasks:
        st.success("当前学科规划任务已全部清空或掌握！")
        return

    for idx, task in enumerate(current_tasks):
        t_label = format_task_type_zyh(task.get("task_type", "learn"))
        with st.container(border=True):
            c_chk, c_main, c_meta = st.columns([0.5, 4.5, 1.5])
            with c_chk:
                done = st.checkbox(
                    "完成",
                    value=bool(task.get("completed", 0)),
                    key=f"task_done_{subject}_{task.get('id', idx)}_{idx}",
                    label_visibility="collapsed",
                )
                task["completed"] = 1 if done else 0
            with c_main:
                title_txt = f"**{task.get('node_name', '')}**  `{t_label}`"
                if done:
                    title_txt = f"~~{task.get('node_name', '')}~~  `已完成`"
                st.markdown(title_txt)
                st.caption(f"调整依据：{task.get('reason', '常规拓扑排程')}")
            with c_meta:
                st.markdown(f"日期：**{task.get('plan_date', '')}**")
                st.caption(f"预计 {task.get('allocated_hours', 1.0)} 小时 · 优先级 P{task.get('priority', 2)}")
