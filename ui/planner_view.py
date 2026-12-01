# -*- coding: utf-8 -*-
"""
动态学习规划页面（赵殷昊维护）。
采用现代时间线分组视图：每日学时控制台、M3 真实动态重排引擎、按日期分组的进度条与打卡卡片，
以及 AI 创建任意计算机学科前置依赖路线。所有自定义函数严格以 _zyh 结尾。
"""

from collections import OrderedDict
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
from ui.styles import format_task_badge_md_zyh, render_page_header_zyh


def group_tasks_by_date_zyh(tasks: list[dict[str, Any]]) -> OrderedDict[str, list[dict[str, Any]]]:
    """将日程任务按计划日期有序分组，便于渲染时间线视图。"""
    grouped: OrderedDict[str, list[dict[str, Any]]] = OrderedDict()
    for t in tasks:
        d_key = str(t.get("plan_date") or "未指定日期")
        grouped.setdefault(d_key, []).append(t)
    return grouped


def render_planner_page_zyh(
    subject: str, nodes: list[dict[str, Any]], tasks: list[dict[str, Any]]
) -> None:
    """渲染 AI 新学科路线创建、真实 M3 动态重排引擎与按日时间线打卡页面。"""
    render_page_header_zyh(
        title=f"动态学习规划器 · {subject}",
        subtitle="融合前置拓扑排序、高危遗忘复习、卡壳补弱与学霸加速，按日学时预算自动排程",
        icon=":material/calendar_month:",
        badges=[
            ("Kahn 拓扑排程", ":material/account_tree:", "blue"),
            ("3 态自适应重排", ":material/auto_fix_high:", "violet"),
        ],
    )

    with st.expander("AI 创建新计算机学科学习路线（支持任意技术方向）", icon=":material/add_circle:"):
        with st.form("create_roadmap_form"):
            new_subj = st.text_input("目标学科 / 技术主题", placeholder="例如：计算机网络、Linux运维、PyTorch深度学习...")
            new_goal = st.text_input("个人学习目标（可选）", placeholder="例如：3周掌握核心原理并完成期末实战项目")
            gen_btn = st.form_submit_button("生成并预览路线", icon=":material/auto_awesome:", type="primary")

        if gen_btn:
            if not new_subj.strip():
                st.warning("请先输入目标学科或技术主题。", icon=":material/warning:")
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
                pre = "、".join(nd.get("prerequisites") or []) or "起始节点"
                st.markdown(
                    f"{i}. **{nd.get('name')}** "
                    f":blue-badge[难度 {nd.get('difficulty')}/5] "
                    f":gray-badge[{nd.get('estimated_hours')}h] "
                    f":violet-badge[前置：{pre}]"
                )
            c_ok, c_ref = st.columns([2, 1])
            if c_ok.button(
                f"确认写入《{p_subj}》并生成初始拓扑日程",
                icon=":material/check:",
                type="primary",
                width="stretch",
            ):
                saved_ids = save_generated_roadmap_zyh(p_subj, p_nodes)
                if saved_ids:
                    init_plan = generate_initial_plan_zyh(
                        p_subj, daily_hours=float(st.session_state.get("daily_hours", 2.0))
                    )
                    st.success(
                        f"已写入 {len(saved_ids)} 个知识点并自动生成 {len(init_plan.get('tasks', []))} 条日程！点击右侧刷新即可在侧边栏切换。",
                        icon=":material/check_circle:",
                    )
                else:
                    st.error("写入数据库失败，请检查数据库状态。", icon=":material/error:")
            if c_ref.button("刷新学科列表", icon=":material/refresh:", width="stretch"):
                st.rerun()

    # 顶部控制面板卡片
    with st.container(border=True):
        ctrl_l, ctrl_m, ctrl_r = st.columns([2.4, 1.5, 1.4], vertical_alignment="bottom")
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
        with ctrl_m:
            if st.button(
                "一键动态重排",
                icon=":material/auto_fix_high:",
                type="primary",
                width="stretch",
            ):
                res = trigger_dynamic_replan_zyh(subject, daily_hours, trigger_reason="hours_changed")
                if res.get("ok"):
                    st.session_state.setdefault("last_replan_adjustments", {})[subject] = res.get("adjustments", [])
                    st.toast(f"动态重排完成，生成 {len(res.get('tasks', []))} 条日程！", icon=":material/check_circle:")
                else:
                    st.error("；".join(res.get("adjustments") or ["重排失败"]), icon=":material/error:")
        with ctrl_r:
            if st.button(
                "重建初始拓扑",
                icon=":material/account_tree:",
                width="stretch",
            ):
                res = generate_initial_plan_zyh(subject, daily_hours)
                if res.get("ok"):
                    st.session_state.setdefault("last_replan_adjustments", {})[subject] = [res.get("summary", "已重建初始排程")]
                    st.toast("已按拓扑依赖重新生成初始日程！", icon=":material/info:")
                else:
                    st.error(res.get("summary", "生成失败"), icon=":material/error:")

    last_adjs = st.session_state.get("last_replan_adjustments", {}).get(subject)
    if last_adjs:
        st.info(" ｜ ".join(last_adjs), title="最近一次动态重排摘要", icon=":material/tune:")

    current_tasks = load_tasks_zyh(subject, daily_hours=daily_hours)
    if not current_tasks:
        st.success("当前学科暂无待执行规划任务，可点击上方「一键动态重排」或前往刷题检验掌握度！", icon=":material/celebration:")
        return

    # 整体进度条
    done_total = sum(1 for t in current_tasks if t.get("completed"))
    st.progress(
        done_total / len(current_tasks),
        text=f"当前日程完成进度：{done_total} / {len(current_tasks)} 项（{int(done_total / len(current_tasks) * 100)}%）",
    )

    # 按日期分组时间线卡片
    grouped = group_tasks_by_date_zyh(current_tasks)
    for plan_date, day_tasks in grouped.items():
        day_hours = round(sum(float(t.get("allocated_hours", 0)) for t in day_tasks), 2)
        day_done = sum(1 for t in day_tasks if t.get("completed"))
        with st.container(horizontal=True, vertical_alignment="center"):
            st.markdown(f"##### :material/event: {plan_date}")
            st.badge(f"{len(day_tasks)} 项 · {day_hours:g}h", color="blue")
            if day_done == len(day_tasks):
                st.badge("当日已清零", icon=":material/done_all:", color="green")

        for idx, task in enumerate(day_tasks):
            old_done = bool(task.get("completed", 0))
            task_id = task.get("id")
            with st.container(border=True):
                c_chk, c_main, c_meta = st.columns([0.45, 4.7, 1.4], vertical_alignment="center")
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
                    t_badge = format_task_badge_md_zyh(task.get("task_type", "learn"))
                    name_txt = f"~~{task.get('node_name', '')}~~" if new_done else f"**{task.get('node_name', '')}**"
                    done_badge = " :green-badge[:material/check: 已完成]" if new_done else ""
                    st.markdown(f"{name_txt}  {t_badge}{done_badge}")
                    st.caption(f"排程依据：{task.get('reason', '常规拓扑排程')}")
                with c_meta:
                    with st.container(horizontal=True, horizontal_alignment="right"):
                        st.badge(f"{task.get('allocated_hours', 1.0):g}h", icon=":material/schedule:", color="gray")
                        p_val = int(task.get("priority", 2))
                        st.badge(f"P{p_val}", color="red" if p_val == 1 else "gray")
