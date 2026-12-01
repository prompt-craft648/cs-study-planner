# -*- coding: utf-8 -*-
"""
动态学习规划页面（赵殷昊维护）。
全链路接通李政 M3 planner.py：真实前置拓扑排程、每日学时动态重排与任务完成打卡持久化，
并支持 AI 创建任意计算机学科前置路线并自动生成初始日程。
"""

from typing import Any
import streamlit as st

from services.ai_helper import generate_learning_roadmap_zyh
from services.data_bridge import (
    generate_initial_plan_zyh,
    load_tasks_zyh,
    save_generated_roadmap_zyh,
    toggle_task_done_zyh,
    trigger_dynamic_replan_zyh,
)
from ui.styles import format_task_type_zyh


def render_planner_page_zyh(
    subject: str, nodes: list[dict[str, Any]], tasks: list[dict[str, Any]]
) -> None:
    """渲染 AI 新学科路线创建、真实 M3 动态重排引擎与任务打卡页面。"""
    st.subheader(f"动态学习规划器 · {subject}")
    st.caption("已接通李政 M3 真实动态规划引擎：自动融合前置拓扑排序、高危遗忘复习、卡壳补弱与学霸加速。")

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
            if st.button(f"确认将《{p_subj}》写入数据库并生成初始规划", type="primary"):
                saved_ids = save_generated_roadmap_zyh(p_subj, p_nodes)
                if saved_ids:
                    init_plan = generate_initial_plan_zyh(
                        p_subj, daily_hours=float(st.session_state.get("daily_hours", 2.0))
                    )
                    st.success(
                        f"已写入 {len(saved_ids)} 个知识点并自动生成 {len(init_plan.get('tasks', []))} 条拓扑日程！"
                        f"请点下方刷新后在左侧边栏切换《{p_subj}》。"
                    )
                    if st.button("立即刷新学科列表"):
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
        st.markdown("**真实动态规划重排引擎（M3 已接通）**")
        b1, b2 = st.columns(2)
        if b1.button("按最新学情与学时一键重排", type="primary", use_container_width=True):
            res = trigger_dynamic_replan_zyh(subject, daily_hours, trigger_reason="hours_changed")
            if res.get("ok"):
                st.session_state.setdefault("last_replan_adjustments", {})[subject] = res.get("adjustments", [])
                st.success(f"动态重排成功！已重新生成 {len(res.get('tasks', []))} 条日程并写入 SQLite。")
            else:
                st.error("；".join(res.get("adjustments") or ["重排失败"]))
        if b2.button("重新生成初始拓扑日程", use_container_width=True):
            res = generate_initial_plan_zyh(subject, daily_hours)
            if res.get("ok"):
                st.session_state.setdefault("last_replan_adjustments", {})[subject] = [res.get("summary", "已重建初始排程")]
                st.info(f"已重新生成 {len(res.get('tasks', []))} 条初始拓扑排程。")
            else:
                st.error(res.get("summary", "生成失败"))

    last_adjs = st.session_state.get("last_replan_adjustments", {}).get(subject)
    if last_adjs:
        st.info("最近一次动态重排摘要：" + " ｜ ".join(last_adjs))

    st.divider()
    current_tasks = load_tasks_zyh(subject, daily_hours=daily_hours)
    if not current_tasks:
        st.success("当前学科暂无待执行规划任务，可点击上方按钮生成或前往刷题检验掌握度！")
        return

    for idx, task in enumerate(current_tasks):
        t_label = format_task_type_zyh(task.get("task_type", "learn"))
        old_done = bool(task.get("completed", 0))
        task_id = task.get("id")
        with st.container(border=True):
            c_chk, c_main, c_meta = st.columns([0.5, 4.5, 1.6])
            with c_chk:
                new_done = st.checkbox(
                    "完成",
                    value=old_done,
                    key=f"task_done_{subject}_{task_id}_{idx}",
                    label_visibility="collapsed",
                )
                if new_done != old_done and isinstance(task_id, int):
                    if toggle_task_done_zyh(task_id, new_done):
                        st.rerun()
            with c_main:
                title_txt = f"**{task.get('node_name', '')}**  `{t_label}`"
                if new_done:
                    title_txt = f"~~{task.get('node_name', '')}~~  `已完成`"
                st.markdown(title_txt)
                st.caption(f"排程与调整依据：{task.get('reason', '常规拓扑排程')}")
            with c_meta:
                st.markdown(f"日期：**{task.get('plan_date', '')}**")
                st.caption(f"分配 {task.get('allocated_hours', 1.0)} 小时 · 优先级 P{task.get('priority', 2)}")
