# -*- coding: utf-8 -*-
"""
动态学习规划页面（赵殷昊维护）。
性能优化版：将进度条、仅看未完成筛选与按日时间线打卡隔离进 @st.fragment，
打卡使用 on_change 回调直写数据库（无手工 st.rerun()，告别整页闪烁与滚动条回弹）。
所有自定义函数严格以 _zyh 结尾。
"""

from collections import OrderedDict
from datetime import date, timedelta
import time
from typing import Any
import streamlit as st

from services.ai_helper import generate_learning_roadmap_zyh, get_roadmap_presets_zyh
from services.data_bridge import (
    batch_toggle_tasks_done_zyh,
    delete_knowledge_node_zyh,
    delete_subject_zyh,
    generate_initial_plan_zyh,
    load_critical_path_zyh,
    load_nodes_zyh,
    load_overdue_tasks_zyh,
    load_tasks_zyh,
    save_generated_roadmap_zyh,
    toggle_task_done_zyh,
    trigger_dynamic_replan_zyh,
    upsert_knowledge_node_zyh,
)
from services.exporter import build_ics_calendar_zyh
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


def calc_pomodoro_remaining_zyh(
    end_ts: float | None,
    paused_left: int,
    running: bool,
    now_ts: float,
) -> tuple[int, str]:
    """计算番茄钟当前剩余秒数与 MM:SS 格式化倒计时文本。"""
    if running and end_ts is not None:
        rem = max(0, int(round(end_ts - now_ts)))
    else:
        rem = max(0, int(paused_left))
    mins, secs = divmod(rem, 60)
    return rem, f"{mins:02d}:{secs:02d}"


@st.fragment(run_every=1)
def render_pomodoro_tick_zyh() -> None:
    """每秒局部刷新的番茄钟倒计时显示片段（仅在计时运行期间挂载）。"""
    total_secs = max(60, int(st.session_state.get("pomo_total_secs", 25 * 60)))
    end_ts = st.session_state.get("pomo_end_ts")
    rem, label = calc_pomodoro_remaining_zyh(end_ts, 0, True, time.time())
    if rem <= 0:
        st.session_state["pomo_running"] = False
        st.session_state["pomo_paused_left"] = 0
        st.session_state["pomo_end_ts"] = None
        if not st.session_state.get("pomo_session_counted"):
            st.session_state["pomo_completed_count"] = int(st.session_state.get("pomo_completed_count", 0)) + 1
            st.session_state["pomo_session_counted"] = True
        st.success(
            "本轮专注计时已圆满结束！可点击下方「完成并打卡」，或一键切入 5 分钟短休放松。",
            title="番茄钟完成提醒",
            icon=":material/notifications_active:",
        )
        st.progress(1.0, text="倒计时 00:00 · 已完成本轮专注")
        return
    ratio = max(0.0, min(1.0, 1.0 - (rem / total_secs)))
    st.metric("专注倒计时", label, delta="运行中", delta_color="off", delta_arrow="off", border=True)
    st.progress(ratio, text=f"专注进度 {int(ratio * 100)}%")


@st.fragment
def render_pomodoro_fragment_zyh(subject: str, daily_hours: float) -> None:
    """局部刷新片段：番茄钟专注计时器，支持绑定未完成日程任务并一键联动打卡。"""
    tasks = load_tasks_zyh(subject, daily_hours=daily_hours)
    pending_tasks = [t for t in tasks if not t.get("completed") and isinstance(t.get("id"), int)]
    task_options = ["自由专注学习（不绑定任务）"] + [
        f"[{t.get('plan_date', '')}] {t.get('node_name', '')} ({t.get('allocated_hours', 1.0):g}h)"
        for t in pending_tasks
    ]

    presets = {"15 分钟": 15 * 60, "25 分钟": 25 * 60, "45 分钟": 45 * 60, "5 分钟短休": 5 * 60}
    c_task, c_preset = st.columns([2.4, 2.0], vertical_alignment="bottom")
    with c_task:
        chosen_label = st.selectbox(
            "关联待完成任务",
            task_options,
            key=f"pomo_bind_task_{subject}",
        )
    with c_preset:
        preset_name = st.segmented_control(
            "专注时长",
            options=list(presets.keys()),
            default="25 分钟",
            required=True,
            key=f"pomo_preset_{subject}",
        )

    preset_secs = presets.get(preset_name, 25 * 60)
    if "pomo_total_secs" not in st.session_state:
        st.session_state["pomo_total_secs"] = preset_secs
    if "pomo_paused_left" not in st.session_state:
        st.session_state["pomo_paused_left"] = preset_secs
    if not st.session_state.get("pomo_running") and st.session_state.get("pomo_last_preset") != preset_name:
        st.session_state["pomo_last_preset"] = preset_name
        st.session_state["pomo_total_secs"] = preset_secs
        st.session_state["pomo_paused_left"] = preset_secs

    is_running = bool(st.session_state.get("pomo_running", False))
    if is_running:
        render_pomodoro_tick_zyh()
    else:
        paused_left = int(st.session_state.get("pomo_paused_left", preset_secs))
        _, static_label = calc_pomodoro_remaining_zyh(None, paused_left, False, time.time())
        done_cnt = int(st.session_state.get("pomo_completed_count", 0))
        st.metric(
            "专注倒计时",
            static_label,
            delta=f"已完成 {done_cnt} 轮" if done_cnt else "待启动",
            delta_color="off",
            delta_arrow="off",
            border=True,
        )

    bound_task = None
    if chosen_label != task_options[0]:
        idx = task_options.index(chosen_label) - 1
        if 0 <= idx < len(pending_tasks):
            bound_task = pending_tasks[idx]

    b1, b2, b3, b4 = st.columns(4, gap="small")
    with b1:
        if st.button("开始专注", icon=":material/play_arrow:", type="primary", disabled=is_running, width="stretch"):
            left_s = int(st.session_state.get("pomo_paused_left", preset_secs))
            if left_s <= 0:
                left_s = preset_secs
                st.session_state["pomo_total_secs"] = preset_secs
            st.session_state["pomo_end_ts"] = time.time() + left_s
            st.session_state["pomo_running"] = True
            st.session_state["pomo_session_counted"] = False
            st.rerun()
    with b2:
        if st.button("暂停", icon=":material/pause:", disabled=not is_running, width="stretch"):
            rem, _ = calc_pomodoro_remaining_zyh(st.session_state.get("pomo_end_ts"), 0, True, time.time())
            st.session_state["pomo_paused_left"] = rem
            st.session_state["pomo_running"] = False
            st.session_state["pomo_end_ts"] = None
            st.rerun()
    with b3:
        if st.button("重置", icon=":material/restart_alt:", width="stretch"):
            st.session_state["pomo_running"] = False
            st.session_state["pomo_end_ts"] = None
            st.session_state["pomo_total_secs"] = preset_secs
            st.session_state["pomo_paused_left"] = preset_secs
            st.session_state["pomo_session_counted"] = False
            st.rerun()
    with b4:
        if st.button(
            "完成并打卡",
            icon=":material/task_alt:",
            disabled=bound_task is None,
            width="stretch",
        ):
            if bound_task is not None:
                ok = toggle_task_done_zyh(
                    int(bound_task["id"]),
                    True,
                    node_id=bound_task.get("node_id") if isinstance(bound_task.get("node_id"), int) else None,
                )
                if ok:
                    if not st.session_state.get("pomo_session_counted"):
                        st.session_state["pomo_completed_count"] = int(st.session_state.get("pomo_completed_count", 0)) + 1
                    st.session_state["pomo_session_counted"] = False
                    st.session_state["pomo_running"] = False
                    st.session_state["pomo_end_ts"] = None
                    st.session_state["pomo_paused_left"] = preset_secs
                    st.toast(f"已完成专注并打卡「{bound_task.get('node_name', '')}」！", icon=":material/check_circle:")
                    st.rerun(scope="app")

    if not is_running and int(st.session_state.get("pomo_paused_left", preset_secs)) == 0:
        if st.button("一键开始 5 分钟短休", icon=":material/coffee:", width="content", key=f"pomo_short_break_{subject}"):
            st.session_state["pomo_total_secs"] = 5 * 60
            st.session_state["pomo_paused_left"] = 5 * 60
            st.session_state["pomo_end_ts"] = time.time() + 5 * 60
            st.session_state["pomo_running"] = True
            st.session_state["pomo_session_counted"] = False
            st.rerun()


def render_node_manager_body_zyh(subject: str, daily_hours: float) -> None:
    """在右侧抽屉内渲染单节点新增、编辑、环依赖检测与删除交互表单。"""
    nodes = load_nodes_zyh(subject)
    mode = st.segmented_control(
        "知识点操作模式",
        options=["新增知识点", "编辑或删除节点"],
        default="新增知识点",
        required=True,
        label_visibility="collapsed",
        key=f"node_mgr_mode_{subject}",
    )

    if mode == "新增知识点":
        existing_names = [str(n.get("name", "")) for n in nodes if n.get("name")]
        with st.form(f"add_node_form_{subject}"):
            c1, c2, c3 = st.columns([2.4, 1.0, 1.0])
            with c1:
                new_name = st.text_input("知识点名称", placeholder="例如：装饰器与闭包、B+树索引...")
            with c2:
                new_hours = st.number_input("预估学时(h)", min_value=0.5, max_value=20.0, value=1.5, step=0.5)
            with c3:
                new_diff = st.number_input("难度(1-5)", min_value=1, max_value=5, value=2, step=1)
            new_desc = st.text_input("学习要点说明（可选）", placeholder="简要描述该节点的学习目标与重难点")
            new_prereqs = st.multiselect("前置依赖知识点（可选）", options=existing_names)
            auto_replan = st.checkbox("保存后自动按拓扑重排日程", value=True)
            add_btn = st.form_submit_button("添加知识点", icon=":material/add_circle:", type="primary")

        if add_btn:
            ok, msg = upsert_knowledge_node_zyh(
                subject=subject,
                name=new_name,
                description=new_desc,
                prerequisites=new_prereqs,
                estimated_hours=float(new_hours),
                difficulty=int(new_diff),
            )
            if ok:
                if auto_replan:
                    trigger_dynamic_replan_zyh(subject, daily_hours, trigger_reason="manual")
                st.toast(msg, icon=":material/check_circle:")
                st.rerun(scope="app")
            else:
                st.error(msg, icon=":material/error:")
    else:
        if not nodes:
            st.caption("当前学科暂无可编辑知识点。")
            return
        node_names = [str(n.get("name", "")) for n in nodes]
        chosen_name = st.selectbox("选择要编辑或删除的知识点", node_names, key=f"edit_node_sel_{subject}")
        target = next((n for n in nodes if n.get("name") == chosen_name), nodes[0])
        target_id = target.get("id")
        other_names = [nm for nm in node_names if nm != chosen_name]
        default_pres = [p for p in (target.get("prerequisites") or []) if p in other_names]

        with st.form(f"edit_node_form_{subject}_{target_id}"):
            c1, c2, c3 = st.columns([2.4, 1.0, 1.0])
            with c1:
                edit_name = st.text_input("知识点名称", value=str(target.get("name", "")))
            with c2:
                edit_hours = st.number_input(
                    "预估学时(h)",
                    min_value=0.5,
                    max_value=20.0,
                    value=float(target.get("estimated_hours", 1.5)),
                    step=0.5,
                )
            with c3:
                edit_diff = st.number_input(
                    "难度(1-5)",
                    min_value=1,
                    max_value=5,
                    value=int(target.get("difficulty", 2)),
                    step=1,
                )
            edit_desc = st.text_input("学习要点说明", value=str(target.get("description", "")))
            edit_prereqs = st.multiselect("前置依赖知识点", options=other_names, default=default_pres)
            auto_replan_edit = st.checkbox("保存后自动按拓扑重排日程", value=True)
            save_btn = st.form_submit_button("保存修改", icon=":material/save:", type="primary")

        if save_btn and isinstance(target_id, int):
            ok, msg = upsert_knowledge_node_zyh(
                subject=subject,
                name=edit_name,
                description=edit_desc,
                prerequisites=edit_prereqs,
                estimated_hours=float(edit_hours),
                difficulty=int(edit_diff),
                node_id=target_id,
            )
            if ok:
                if auto_replan_edit:
                    trigger_dynamic_replan_zyh(subject, daily_hours, trigger_reason="manual")
                st.toast(msg, icon=":material/check_circle:")
                st.rerun(scope="app")
            else:
                st.error(msg, icon=":material/error:")

        can_del_node = len(nodes) > 1 and isinstance(target_id, int)
        with st.popover("删除该知识点", icon=":material/delete_outline:", width="content"):
            if can_del_node:
                st.warning(f"将删除「{chosen_name}」及其关联任务与测验记录，并自动清理其余节点的前置引用。")
                if st.button(
                    f"确认删除「{chosen_name}」",
                    type="primary",
                    key=f"confirm_del_node_{subject}_{target_id}",
                    width="stretch",
                ):
                    ok, msg = delete_knowledge_node_zyh(int(target_id), subject)
                    if ok:
                        trigger_dynamic_replan_zyh(subject, daily_hours, trigger_reason="manual")
                        st.toast(msg, icon=":material/delete:")
                        st.rerun(scope="app")
                    else:
                        st.error(msg, icon=":material/error:")
            else:
                st.caption("每个学科至少保留 1 个知识点，无法删除最后一个节点。")


def render_planner_timeline_body_zyh(subject: str, daily_hours: float) -> None:
    """渲染当前学科进度条、仅看未完成开关、.ics 日历导出与按日可折叠任务时间线。"""
    current_tasks = load_tasks_zyh(subject, daily_hours=daily_hours)
    if not current_tasks:
        st.success("当前学科暂无待执行规划任务，可点击上方「按学情动态重排」或前往刷题检验掌握度！", icon=":material/celebration:")
        return

    today_iso = date.today().isoformat()
    overdue_rows = load_overdue_tasks_zyh(subject=subject, today=today_iso)
    overdue_cnt = len(overdue_rows) if overdue_rows else sum(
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
    prog_col, filter_col, ics_col = st.columns([3.4, 1.3, 1.2], vertical_alignment="center")
    with prog_col:
        st.progress(
            done_total / len(current_tasks),
            text=f"当前日程完成进度：{done_total} / {len(current_tasks)} 项（{int(done_total / len(current_tasks) * 100)}%）",
        )
    with filter_col:
        only_pending = st.toggle(
            "仅看未完成",
            value=False,
            key=f"planner_only_pending_{subject}",
            persist_state="session",
        )
    with ics_col:
        st.download_button(
            label="导出日历 (.ics)",
            icon=":material/event:",
            data=lambda: build_ics_calendar_zyh(subject, current_tasks),
            file_name=f"{subject}_动态学习日程.ics",
            mime="text/calendar",
            on_click="ignore",
            width="stretch",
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
            pending_in_day = [t for t in day_tasks if not t.get("completed") and isinstance(t.get("id"), int)]
            if len(pending_in_day) >= 2:
                with st.container(horizontal=True, horizontal_alignment="right"):
                    if st.button(
                        f"一键打卡本组全部 {len(pending_in_day)} 项",
                        icon=":material/done_all:",
                        key=f"batch_done_{subject}_{plan_date}_{g_idx}",
                        width="content",
                    ):
                        cnt = batch_toggle_tasks_done_zyh(pending_in_day, completed=True)
                        if cnt > 0:
                            for done_t in pending_in_day:
                                st.session_state.pop(f"task_done_{subject}_{done_t['id']}", None)
                            st.toast(f"已批量完成 {plan_date} 的 {cnt} 项学习任务！", icon=":material/check_circle:")
                            st.rerun()

            for idx, task in enumerate(day_tasks):
                old_done = bool(task.get("completed", 0))
                task_id = task.get("id")
                node_id = task.get("node_id")
                node_name = str(task.get("node_name", ""))
                t_type = str(task.get("task_type", "learn"))
                is_task_overdue = (not old_done) and (plan_date < today_iso)
                chk_key = f"task_done_{subject}_{task_id}" if isinstance(task_id, int) else f"task_done_{subject}_tmp_{idx}"

                clean_reason = format_plan_reason_zyh(str(task.get("reason", "")))
                if {"review", "learn"} <= node_task_types.get(node_name, set()):
                    if t_type == "review":
                        clean_reason += " · 快速回顾已学要点（独立于后续系统新学）"
                    elif t_type == "learn":
                        clean_reason += " · 按前置依赖深入学习本节"

                with st.container(border=True):
                    c_chk, c_main, c_meta, c_quiz = st.columns([0.42, 4.15, 1.25, 0.92], vertical_alignment="center")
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
                    with c_quiz:
                        if node_name and st.button(
                            "刷题",
                            icon=":material/quiz:",
                            key=f"task_go_quiz_{subject}_{task_id or idx}_{g_idx}",
                            width="stretch",
                        ):
                            st.session_state["pending_quiz_node"] = node_name
                            st.session_state["pending_quiz_view"] = "在线自测"
                            st.session_state["pending_switch_page"] = "AI 刷题与错题本"
                            st.rerun(scope="app")


@st.dialog("创建新计算机学科学习路线", position="right", width="medium")
def open_create_roadmap_dialog_zyh() -> None:
    """右侧抽屉弹窗：提供热门专业课程一键模板与 AI/离线生成 6 节点拓扑学习路线。"""
    st.caption("可直接点击下方热门 CS 课程模板一键预览，或输入任意计算机方向主题自定义生成。")
    presets = get_roadmap_presets_zyh()
    picked_preset = st.pills(
        "热门计算机专业课程模板",
        options=list(presets.keys()),
        selection_mode="single",
        key="roadmap_preset_pills",
    )
    if picked_preset and picked_preset != st.session_state.get("_last_roadmap_preset"):
        st.session_state["_last_roadmap_preset"] = picked_preset
        with st.spinner(f"正在装载《{picked_preset}》专业 DAG 路线..."):
            roadmap_pack = generate_learning_roadmap_zyh(
                subject=picked_preset,
                goal=str(presets[picked_preset]["goal"]),
                api_key="",
            )
            st.session_state["preview_roadmap"] = {
                "subject": picked_preset,
                "pack": roadmap_pack,
            }
    elif not picked_preset:
        st.session_state["_last_roadmap_preset"] = None

    with st.form("create_roadmap_form"):
        new_subj = st.text_input("目标学科 / 技术主题", placeholder="例如：计算机网络、Linux运维、PyTorch深度学习...")
        new_goal = st.text_input("个人学习目标（可选）", placeholder="例如：3周掌握核心原理并完成期末实战项目")
        gen_btn = st.form_submit_button("生成并预览路线", icon=":material/auto_awesome:", type="primary", width="stretch")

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
                st.rerun(scope="app")
            else:
                st.error("写入数据库失败，请检查数据库状态。", icon=":material/error:")


@st.dialog("管理当前学科知识点", position="right", width="medium")
def open_node_manager_dialog_zyh(subject: str, daily_hours: float) -> None:
    """右侧抽屉弹窗：集中承载单节点增删改与前置依赖环检测面板。"""
    st.caption(f"当前编辑学科：《{subject}》，保存后可自动按最新拓扑重排日程。")
    render_node_manager_body_zyh(subject, daily_hours)


@st.fragment
def render_planner_workspace_fragment_zyh(
    subject: str,
    nodes: list[dict[str, Any]],
    all_subjects: list[str] | None = None,
) -> None:
    """局部刷新片段：动态学时滑块、考试日期倒排、一键采纳重排与任务打卡时间线均在局部完成。"""
    pending_hrs = st.session_state.pop("pending_planner_hours", None)
    if isinstance(pending_hrs, (int, float)):
        clamped_hrs = round(min(6.0, max(0.5, float(pending_hrs) * 2)) / 2, 1)
        st.session_state["daily_hours"] = clamped_hrs
        st.session_state["planner_hours_slider"] = clamped_hrs
    elif "planner_hours_slider" not in st.session_state:
        st.session_state["planner_hours_slider"] = float(st.session_state.get("daily_hours", 2.0))

    with st.container(border=True):
        ctrl_l, ctrl_exam, ctrl_btn, ctrl_manage = st.columns([2.2, 1.4, 1.5, 1.2], vertical_alignment="bottom")
        with ctrl_l:
            daily_hours = st.slider(
                "每日可投入学习时长（小时）",
                min_value=0.5,
                max_value=6.0,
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
                res = trigger_dynamic_replan_zyh(
                    subject,
                    daily_hours,
                    trigger_reason="hours_changed",
                    exam_date=exam_date.isoformat(),
                )
                if res.get("ok"):
                    clean_adjs = [format_plan_reason_zyh(a) for a in (res.get("adjustments") or [])]
                    st.session_state.setdefault("last_replan_adjustments", {})[subject] = clean_adjs
                    st.toast(f"动态重排完成，生成 {len(res.get('tasks', []))} 条日程！", icon=":material/check_circle:")
                else:
                    st.error("；".join(res.get("adjustments") or ["重排失败"]), icon=":material/error:")
        with ctrl_manage:
            can_delete = bool(all_subjects and len(all_subjects) > 1)
            with st.popover("删除学科", icon=":material/delete_outline:", width="stretch"):
                if can_delete:
                    st.warning(
                        f"危险操作：将永久删除《{subject}》的全部知识点、日程与测验记录，且不可撤销。",
                        icon=":material/warning:",
                    )
                    if st.button(
                        f"确认永久删除《{subject}》",
                        type="primary",
                        key=f"del_subj_btn_{subject}",
                        width="stretch",
                    ):
                        if delete_subject_zyh(subject):
                            st.toast(f"已删除学科《{subject}》。", icon=":material/delete:")
                            st.rerun(scope="app")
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
                rec_h = float(budget_info["recommended_hours"])
                warn_c, adopt_c = st.columns([3.6, 1.4], vertical_alignment="center")
                with warn_c:
                    st.warning(
                        f"距目标日仅剩 **{budget_info['days_left']} 天**，未掌握余量 **{budget_info['remaining_hours']:g}h**；"
                        f"建议将每日学时调高至 **{rec_h:g}h**。",
                        icon=":material/alarm:",
                    )
                with adopt_c:
                    if st.button(
                        f"采纳 {rec_h:g}h 并重排",
                        icon=":material/bolt:",
                        type="primary",
                        width="stretch",
                        key=f"adopt_budget_btn_{subject}",
                    ):
                        step_h = round(min(6.0, max(0.5, round(rec_h * 2) / 2)), 1)
                        res_adopt = trigger_dynamic_replan_zyh(
                            subject,
                            step_h,
                            trigger_reason="hours_changed",
                            exam_date=exam_date.isoformat(),
                        )
                        if res_adopt.get("ok"):
                            st.session_state["pending_planner_hours"] = step_h
                            clean_adjs = [format_plan_reason_zyh(a) for a in (res_adopt.get("adjustments") or [])]
                            st.session_state.setdefault("last_replan_adjustments", {})[subject] = clean_adjs
                            st.toast(f"已采纳每日 {step_h:g}h 并完成动态重排！", icon=":material/check_circle:")
                            st.rerun()

    last_adjs = st.session_state.get("last_replan_adjustments", {}).get(subject)
    if last_adjs:
        st.info(
            " ｜ ".join(format_plan_reason_zyh(a) for a in last_adjs),
            title="最近一次重排说明",
            icon=":material/tune:",
        )

    render_planner_timeline_body_zyh(subject, daily_hours)


def render_planner_page_zyh(
    subject: str,
    nodes: list[dict[str, Any]],
    tasks: list[dict[str, Any]],
    all_subjects: list[str] | None = None,
) -> None:
    """渲染动态学习规划器：顶部工具条（侧边抽屉建路线/管节点 + 番茄钟开关）与局部刷新控制台时间线。"""
    del tasks  # 时间线按需读取缓存，确保打卡与重排零延迟同步
    render_page_header_zyh(
        title=f"动态学习规划器 · {subject}",
        subtitle="融合前置拓扑排序、考试倒排预算测算、遗忘复习与卡壳补弱，按日学时自动排程",
        icon=":material/calendar_month:",
        badges=[
            ("拓扑依赖排程", ":material/account_tree:", "blue"),
            ("考试倒排 + 自适应重排", ":material/auto_fix_high:", "violet"),
        ],
    )

    daily_hours_cur = float(st.session_state.get("daily_hours", 2.0))
    t_new, t_edit, t_pomo, t_spacer = st.columns([1.4, 1.4, 1.4, 1.8], vertical_alignment="center")
    with t_new:
        if st.button("新建学科路线", icon=":material/add_circle:", width="stretch", key=f"open_roadmap_btn_{subject}"):
            open_create_roadmap_dialog_zyh()
    with t_edit:
        if st.button("编辑知识图谱", icon=":material/account_tree:", width="stretch", key=f"open_node_mgr_btn_{subject}"):
            open_node_manager_dialog_zyh(subject, daily_hours_cur)
    with t_pomo:
        show_pomo = st.toggle(
            "专注番茄钟",
            value=bool(st.session_state.get("pomo_running", False)),
            key=f"planner_show_pomo_{subject}",
        )
    with t_spacer:
        cp_info = load_critical_path_zyh(nodes)
        cp_suffix = f" · 关键路径 {cp_info['total_hours']:g}h" if cp_info.get("path") else ""
        st.caption(f"当前学科共 **{len(nodes)}** 个知识点{cp_suffix} · 支持侧边抽屉快速微调图谱")

    if show_pomo or st.session_state.get("pomo_running"):
        with st.container(border=True):
            st.markdown("##### :material/timer: 专注学习番茄钟")
            render_pomodoro_fragment_zyh(subject, daily_hours_cur)

    render_planner_workspace_fragment_zyh(subject, nodes, all_subjects=all_subjects)
