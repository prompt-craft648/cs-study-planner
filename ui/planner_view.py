# -*- coding: utf-8 -*-
"""
动态学习规划页面（赵殷昊维护）。
支持 AI 创建任意计算机学科前置依赖路线并写入 SQLite、每日学时调整与动态重排演示。
"""

from datetime import date, timedelta
from typing import Any
import streamlit as st

from services.ai_helper import generate_learning_roadmap_zyh
from services.data_bridge import save_generated_roadmap_zyh
from services.mock_provider import get_mock_plan_zyh
from ui.styles import format_task_type_zyh


def render_planner_page_zyh(
    subject: str, nodes: list[dict[str, Any]], tasks: list[dict[str, Any]]
) -> None:
    """渲染 AI 新学科路线创建与动态学习规划页面。"""
    st.subheader(f"动态学习规划器 · {subject}")
    st.caption("结合知识点前置依赖与遗忘曲线动态排程，支持学霸加速、卡壳补弱与逾期平滑重排。")

    with st.expander("AI 创建新计算机学科学习路线（支持任意技术方向）"):
        with st.form("create_roadmap_form"):
            new_subj = st.text_input("目标学科/技术主题", placeholder="例如：计算机网络、Linux运维、PyTorch深度学习...")
            new_goal = st.text_input("个人学习目标（可选）", placeholder="例如：3周掌握核心原理并完成期末实战项目")
            gen_btn = st.form_submit_button("生成并预览路线")

        if gen_btn:
            if not new_subj.strip():
                st.warning("请先输入目标学科或技术主题。")
            else:
                with st.spinner("正在生成前置依赖学习路线..."):
                    roadmap_pack = generate_learning_roadmap_zyh(
                        subject=new_subj.strip(),
                        goal=new_goal.strip(),
                        api_key=st.session_state.get("ai_api_key", ""),
                        base_url=st.session_state.get("ai_base_url", ""),
                        model=st.session_state.get("ai_model", ""),
                    )
                    st.session_state["preview_roadmap"] = {
                        "subject": new_subj.strip(),
                        "pack": roadmap_pack,
                    }

        if "preview_roadmap" in st.session_state:
            preview = st.session_state["preview_roadmap"]
            p_subj = preview["subject"]
            p_pack = preview["pack"]
            p_nodes = p_pack.get("nodes", [])
            st.caption(f"预览学科：**{p_subj}** ｜ {p_pack.get('message', '')}")
            for i, nd in enumerate(p_nodes, start=1):
                pre = "、".join(nd.get("prerequisites") or []) or "无"
                st.write(
                    f"{i}. **{nd.get('name')}**（难度 {nd.get('difficulty')}/5 · {nd.get('estimated_hours')}h · 前置：{pre}）"
                )
            if st.button(f"确认将《{p_subj}》写入 SQLite 数据库", type="primary"):
                saved_ids = save_generated_roadmap_zyh(p_subj, p_nodes)
                if saved_ids:
                    st.success(f"已成功写入 {len(saved_ids)} 个知识点到数据库！请在左侧边栏切换选择《{p_subj}》（如未立即出现可点下方刷新）。")
                    if st.button("刷新学科列表"):
                        st.rerun()
                else:
                    st.error("写入数据库失败，请检查数据库状态。")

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
