# -*- coding: utf-8 -*-
"""
动态学习规划页面（赵殷昊维护）。
性能优化版：将进度条、仅看未完成筛选与按日时间线打卡隔离进 @st.fragment，
打卡使用 on_change 回调直写数据库（无手工 st.rerun()，告别整页闪烁与滚动条回弹）。
所有自定义函数严格以 _zyh 结尾。
"""

from collections import OrderedDict
from datetime import date, timedelta
from typing import Any
import streamlit as st

from services.ai_helper import generate_learning_roadmap_zyh
from services.data_bridge import (
    delete_subject_zyh,
    generate_initial_plan_zyh,
    load_tasks_zyh,
    save_generated_roadmap_zyh,
    toggle_task_done_zyh,
    trigger_dynamic_replan_zyh,
)
from ui.styles import (
    format_plan_reason_zyh,
    format_task_badge_md_zyh,
    render_page_header_zyh,
)


def group_tasks_by_date_zyh(tasks: list[dict[str, Any]]) -> OrderedDict[str, list[dict[str, Any]]]:
    """将日程任务按计划日期有序分组，便于渲染可折叠时间线视图。"""
    grouped: OrderedDict[str, list[dict[str, Any]]] = OrderedDict()
    for t in tasks:
        d_key = str(t.get("plan_date") or "未指定日期")
        grouped.setdefault(d_key, []).append(t)
    return grouped


def calc_exam_budget_hint_zyh(
    nodes: list[dict[str, Any]], exam_date: date, current_daily_hours: float
) -> dict[str, Any]:
    """根据未掌握知识点的剩余总学时与目标考试日期，测算倒排建议每日学时。"""
    remaining_hours = round(
        sum(float(n.get("estimated_hours", 1.0)) for n in nodes if n.get("status") != "mastered"),
        2,
    )
    days_left = max(1, (exam_date - date.today()).days)
    recommended = round(min(6.0, max(0.5, remaining_hours / days_left)), 1)
    on_track = current_daily_hours * days_left >= remaining_hours
    return {
        "remaining_hours": remaining_hours,
        "days_left": days_left,
        "recommended_hours": recommended,
        "on_track": on_track,
    }


def on_toggle_task_cb_zyh(chk_key: str, task_id: int, node_id: int | None) -> None:
    """任务打卡复选框回调：即时持久化完成状态并同步推进未开始节点，无需额外 st.rerun()。"""
    new_done = bool(st.session_state.get(chk_key, False))
    toggle_task_done_zyh(task_id, new_done, node_id=node_id)


@st.fragment
def render_planner_timeline_fragment_zyh(subject: str, daily_hours: float) -> None:
    """局部刷新片段：仅在任务打卡或切换『仅看未完成』时局部更新进度条与时间线，绝不闪烁顶栏与控制台。"""
    current_tasks = load_tasks_zyh(subject, daily_hours=daily_hours)
    if not current_tasks:
        st.success("当前学科暂无待执行规划任务，可点击上方「按学情动态重排」或前往刷题检验掌握度！", icon=":material/celebration:")
        return

    today_iso = date.today().isoformat()
    overdue_cnt = sum(
        1 for t in current_tasks if not t.get("completed") and str(t.get("plan_date", "")) < today_iso
    )
    if overdue_cnt > 0:
        st.warning(
            f"检测到 **{overdue_cnt} 项** 历史日期未完成（已逾期）任务；点击上方「按学情动态重排」即可从今日起平滑顺延。",
            title="逾期任务提醒",
            icon=":material/history_toggle_off:",
        )

    node_task_types: dict[str, set[str]] = {}
    for t in current_tasks:
        node_task_types.setdefault(str(t.get("node_name", "")), set()).add(str(t.get("task_type", "")))

    done_total = sum(1 for t in current_tasks if t.get("completed"))
    prog_col, filter_col = st.columns([4.2, 1.4], vertical_alignment="center")
    with prog_col:
        st.progress(
            done_total / len(current_tasks),
            text=f"当前日程完成进度：{done_total} / {len(current_tasks)} 项（{int(done_total / len(current_tasks) * 100)}%）",
        )
    with filter_col:
        only_pending = st.checkbox(
            "仅看未完成任务",
            value=False,
            key=f"planner_only_pending_{subject}",
        )

    visible_tasks = [t for t in current_tasks if not t.get("completed")] if only_pending else current_tasks
    if not visible_tasks:
        st.success("当前所有日程任务均已打卡完成！", icon=":material/done_all:")
        return

    grouped = group_tasks_by_date_zyh(visible_tasks)
    for g_idx, (plan_date, day_tasks) in enumerate(grouped.items()):
        day_hours = round(sum(float(t.get("allocated_hours", 0)) for t in day_tasks), 2)
        day_done = sum(1 for t in day_tasks if t.get("completed"))
        is_today = plan_date == today_iso
        is_overdue_day = plan_date < today_iso and day_done < len(day_tasks)

        tag_parts = []
        if is_today:
            tag_parts.append("今天")
        if is_overdue_day:
            tag_parts.append("含逾期")
        if day_done == len(day_tasks):
            tag_parts.append("已清零")
        suffix = f" · {' / '.join(tag_parts)}" if tag_parts else ""
        exp_label = f"{plan_date}{suffix}  ｜  {len(day_tasks)} 项 · 合计 {day_hours:g}h（已完成 {day_done}/{len(day_tasks)}）"

        with st.expander(exp_label, expanded=(is_today or is_overdue_day or g_idx < 2)):
            for idx, task in enumerate(day_tasks):
                old_done = bool(task.get("completed", 0))
                task_id = task.get("id")
                node_id = task.get("node_id")
                node_name = str(task.get("node_name", ""))
                t_type = str(task.get("task_type", "learn"))
                is_task_overdue = (not old_done) and (plan_date < today_iso)
                chk_key = f"task_done_{subject}_{task_id}_{idx}"

                clean_reason = format_plan_reason_zyh(str(task.get("reason", "")))
                if {"review", "learn"} <= node_task_types.get(node_name, set()):
                    if t_type == "review":
                        clean_reason += " · 快速回顾已学要点（独立于后续系统新学）"
                    elif t_type == "learn":
                        clean_reason += " · 按前置依赖深入学习本节"

                with st.container(border=True):
                    c_chk, c_main, c_meta = st.columns([0.45, 4.6, 1.5], vertical_alignment="center")
                    with c_chk:
                        if isinstance(task_id, int):
                            st.checkbox(
                                "完成",
                                value=old_done,
                                key=chk_key,
                                label_visibility="collapsed",
                                on_change=on_toggle_task_cb_zyh,
                                args=(chk_key, task_id, node_id if isinstance(node_id, int) else None),
                            )
                        else:
                            st.checkbox("完成", value=old_done, key=chk_key, label_visibility="collapsed", disabled=True)
                    with c_main:
                        t_badge = format_task_badge_md_zyh(t_type)
                        name_txt = f"~~{node_name}~~" if old_done else f"**{node_name}**"
                        done_badge = " :green-badge[:material/check: 已完成]" if old_done else ""
                        overdue_badge = " :red-badge[:material/warning: 已逾期]" if is_task_overdue else ""
                        st.markdown(f"{name_txt}  {t_badge}{done_badge}{overdue_badge}")
                        st.caption(f"排程依据：{clean_reason}")
                    with c_meta:
                        with st.container(horizontal=True, horizontal_alignment="right"):
                            st.badge(f"{task.get('allocated_hours', 1.0):g}h", icon=":material/schedule:", color="gray")
                            p_val = int(task.get("priority", 2))
                            st.badge(f"P{p_val}", color="red" if p_val == 1 else "gray")


def render_planner_page_zyh(
    subject: str,
    nodes: list[dict[str, Any]],
    tasks: list[dict[str, Any]],
    all_subjects: list[str] | None = None,
) -> None:
    """渲染 AI 新学科路线创建、考试倒排测算、动态重排与局部刷新打卡时间线页面。"""
    del tasks  # 时间线片段按需读取缓存，确保打卡与重排零延迟同步
    render_page_header_zyh(
        title=f"动态学习规划器 · {subject}",
        subtitle="融合前置拓扑排序、考试倒排预算测算、遗忘复习与卡壳补弱，按日学时自动排程",
        icon=":material/calendar_month:",
        badges=[
            ("拓扑依赖排程", ":material/account_tree:", "blue"),
            ("考试倒排 + 自适应重排", ":material/auto_fix_high:", "violet"),
        ],
    )

    create_exp = st.expander(
        "创建新计算机学科学习路线（写入后自动切换）",
        icon=":material/add_circle:",
        on_change="rerun",
    )
    if create_exp.open or "preview_roadmap" in st.session_state:
        with create_exp:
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
                if st.button(
                    f"确认写入《{p_subj}》并自动切换",
                    icon=":material/check:",
                    type="primary",
                    width="stretch",
                ):
                    saved_ids = save_generated_roadmap_zyh(p_subj, p_nodes)
                    if saved_ids:
                        generate_initial_plan_zyh(
                            p_subj, daily_hours=float(st.session_state.get("daily_hours", 2.0))
                        )
                        st.session_state.pop("preview_roadmap", None)
                        st.session_state["pending_switch_subject"] = p_subj
                        st.toast(f"已创建《{p_subj}》并自动切换！", icon=":material/check_circle:")
                        st.rerun()
                    else:
                        st.error("写入数据库失败，请检查数据库状态。", icon=":material/error:")

    # 顶部动态排程与考试倒排控制台
    with st.container(border=True):
        ctrl_l, ctrl_exam, ctrl_btn, ctrl_manage = st.columns([2.1, 1.4, 1.5, 1.3], vertical_alignment="bottom")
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
        with ctrl_exam:
            default_exam = date.today() + timedelta(days=14)
            exam_date = st.date_input(
                "目标考试 / 结课日期",
                value=st.session_state.get(f"exam_date_{subject}", default_exam),
                min_value=date.today() + timedelta(days=1),
                key=f"exam_date_picker_{subject}",
            )
            st.session_state[f"exam_date_{subject}"] = exam_date
        with ctrl_btn:
            if st.button(
                "按学情动态重排",
                icon=":material/auto_fix_high:",
                type="primary",
                width="stretch",
            ):
                res = trigger_dynamic_replan_zyh(subject, daily_hours, trigger_reason="hours_changed")
                if res.get("ok"):
                    clean_adjs = [format_plan_reason_zyh(a) for a in (res.get("adjustments") or [])]
                    st.session_state.setdefault("last_replan_adjustments", {})[subject] = clean_adjs
                    st.toast(f"动态重排完成，生成 {len(res.get('tasks', []))} 条日程！", icon=":material/check_circle:")
                else:
                    st.error("；".join(res.get("adjustments") or ["重排失败"]), icon=":material/error:")
        with ctrl_manage:
            can_delete = bool(all_subjects and len(all_subjects) > 1)
            with st.popover("删除学科", icon=":material/delete_outline:", width="stretch"):
                st.caption(f"危险操作：将级联删除《{subject}》的全部知识点、日程与测验记录。")
                if can_delete:
                    confirm_del = st.checkbox(
                        "我已知晓并确认删除",
                        key=f"del_subj_chk_{subject}",
                    )
                    if st.button(
                        "确认删除该学科",
                        type="primary",
                        disabled=not confirm_del,
                        key=f"del_subj_btn_{subject}",
                        width="stretch",
                    ):
                        if delete_subject_zyh(subject):
                            st.toast(f"已删除学科《{subject}》。", icon=":material/delete:")
                            st.rerun()
                else:
                    st.caption("系统至少保留 1 个学科，当前无法删除。")

        budget_info = calc_exam_budget_hint_zyh(nodes, exam_date, daily_hours)
        if budget_info["remaining_hours"] > 0:
            if budget_info["on_track"]:
                st.caption(
                    f":green-badge[:material/event_available: 倒排测算达标] 距目标日还有 **{budget_info['days_left']} 天**，"
                    f"未掌握知识点余量 **{budget_info['remaining_hours']:g}h**，当前每日 **{daily_hours:g}h** 可按期完成。"
                )
            else:
                st.warning(
                    f"距目标日仅剩 **{budget_info['days_left']} 天**，未掌握余量 **{budget_info['remaining_hours']:g}h**；"
                    f"建议将每日学时调高至 **{budget_info['recommended_hours']:g}h** 并点击「按学情动态重排」。",
                    icon=":material/alarm:",
                )

    last_adjs = st.session_state.get("last_replan_adjustments", {}).get(subject)
    if last_adjs:
        st.info(
            " ｜ ".join(format_plan_reason_zyh(a) for a in last_adjs),
            title="最近一次重排说明",
            icon=":material/tune:",
        )

    render_planner_timeline_fragment_zyh(subject, daily_hours)
