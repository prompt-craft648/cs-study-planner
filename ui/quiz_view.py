# -*- coding: utf-8 -*-
"""
AI 刷题与错题本页面（赵殷昊维护）。
支持从首页或错题本直达指定知识点自测、无默认选项防误交、交卷结果防刷新丢失、
历史记录按知识点与错题筛选、简洁中文时间格式与两行清晰错题对照。
所有自定义函数严格以 _zyh 结尾。
"""

from typing import Any
import streamlit as st

from services.ai_helper import generate_node_quiz_zyh
from services.data_bridge import (
    QUIZ_MASTERED_THRESHOLD,
    QUIZ_WEAK_THRESHOLD,
    apply_quiz_and_update_zyh,
    load_quiz_history_zyh,
    trigger_dynamic_replan_zyh,
)
from services.mock_provider import get_mock_sample_questions_zyh
from ui.styles import (
    format_datetime_cn_zyh,
    format_node_status_zyh,
    format_plan_reason_zyh,
    render_page_header_zyh,
)


def render_quiz_result_panel_zyh(result_pack: dict[str, Any]) -> None:
    """渲染持久化的单次交卷成绩、复习周期变化、重排摘要与逐题解析。"""
    correct = int(result_pack.get("correct", 0))
    total = int(result_pack.get("total", 0))
    rate = float(result_pack.get("rate", 0.0))
    questions = result_pack.get("questions") or []
    user_answers = result_pack.get("user_answers") or {}
    before = result_pack.get("before") or {}
    after = result_pack.get("after") or {}
    hint = str(result_pack.get("hint", ""))
    replan_adjs = result_pack.get("replan_adjs") or []

    st.subheader(
        f"本次自测结果：{correct} / {total}（正确率 {int(round(rate * 100))}%）",
        icon=":material/fact_check:",
    )
    if after:
        if after.get("status") == "weak":
            st.warning(hint, title="复习计划已更新", icon=":material/healing:")
        elif after.get("status") == "mastered":
            st.success(hint, title="复习计划已更新", icon=":material/emoji_events:")
        else:
            st.info(hint, title="复习计划已更新", icon=":material/update:")

        with st.grid(4, gap="small"):
            st.metric(
                "掌握状态",
                format_node_status_zyh(after.get("status", "")),
                delta=f"原：{format_node_status_zyh(before.get('status', ''))}",
                delta_color="off",
                delta_arrow="off",
                border=True,
                height="stretch",
            )
            st.metric(
                "熟练度 (EF)",
                f"{after.get('ef', 2.5):.2f}",
                delta=f"{round(float(after.get('ef', 2.5)) - float(before.get('ef', 2.5)), 2):+.2f}",
                border=True,
                height="stretch",
            )
            st.metric(
                "复习间隔",
                f"{after.get('interval_days', 1)} 天",
                delta=f"原：{before.get('interval_days', 1)} 天",
                delta_color="off",
                delta_arrow="off",
                border=True,
                height="stretch",
            )
            st.metric(
                "下次复习日",
                str(after.get("next_review_date", "-")),
                delta="已同步保存",
                delta_color="off",
                delta_arrow="off",
                border=True,
                height="stretch",
            )

        if replan_adjs:
            st.info(
                " ｜ ".join(format_plan_reason_zyh(a) for a in replan_adjs),
                title="已自动重排后续学习日程",
                icon=":material/auto_fix_high:",
            )
    elif hint:
        st.caption(hint)

    for q in questions:
        chosen = user_answers.get(q["id"])
        is_ok = chosen == q["answer"]
        flag = "回答正确" if is_ok else f"答错了（正确：{q['answer']}）"
        icon_q = ":material/check_circle:" if is_ok else ":material/cancel:"
        with st.expander(f"第 {q['id']} 题解析 · {flag}", icon=icon_q, expanded=not is_ok):
            st.write(q["explanation"])


@st.fragment
def render_wrong_history_fragment_zyh(
    subject: str,
    node_names: list[str],
    quiz_history: list[dict[str, Any]],
    db_connected: bool,
) -> None:
    """局部刷新片段：错题本按知识点与仅看错题筛选仅局部刷新，不牵连整页重绘。"""
    latest_history = load_quiz_history_zyh(subject=subject) if db_connected else quiz_history
    if not latest_history:
        st.caption("当前学科暂无历史测验记录，完成首次自测后将自动归档在此。")
        return

    f_node_col, f_only_col = st.columns([2.6, 1.8], vertical_alignment="bottom")
    history_nodes = ["全部知识点"] + sorted({str(r.get("node_name", "")) for r in latest_history if r.get("node_name")})
    with f_node_col:
        filter_node = st.selectbox("按知识点筛选", history_nodes, key=f"wrong_filter_node_{subject}")
    with f_only_col:
        only_wrong = st.checkbox("仅看有错题的记录", value=False, key=f"wrong_only_chk_{subject}")

    filtered_history = []
    for rec in latest_history:
        if filter_node != "全部知识点" and rec.get("node_name") != filter_node:
            continue
        if only_wrong and not (rec.get("wrong_details") or []):
            continue
        filtered_history.append(rec)

    st.caption(f"共匹配 **{len(filtered_history)}** 条测验记录")
    if not filtered_history:
        st.info("当前筛选条件下暂无符合的测验记录。", icon=":material/filter_list_off:")
        return

    for idx, rec in enumerate(filtered_history):
        score_pct = int(round(float(rec.get("score_rate", 0)) * 100))
        rec_node = str(rec.get("node_name", ""))
        time_cn = format_datetime_cn_zyh(str(rec.get("created_at", "")))
        status_tag = "优秀" if score_pct >= 80 else ("待补强" if score_pct < 60 else "及格")
        header = (
            f"{rec_node}  ｜  正确率 {score_pct}%（{rec.get('correct_count', 0)}/{rec.get('total_questions', 0)} · {status_tag}）"
            f"  ｜  {time_cn}"
        )
        with st.expander(header):
            wrongs = rec.get("wrong_details") or []
            if not wrongs:
                st.success("本次测验全对，无错题记录。", icon=":material/thumb_up:")
            for w in wrongs:
                user_ans = w.get("your_answer") or w.get("answer", "")
                with st.container(border=True):
                    st.markdown(f"**题目**：{w.get('question', '')}")
                    st.markdown(f":red-badge[你的作答] {user_ans}")
                    st.markdown(f":green-badge[正确答案] {w.get('correct_answer', '')}")
                    if w.get("explanation"):
                        st.caption(f"解析：{w.get('explanation', '')}")

            if rec_node in node_names:
                if st.button(
                    f"重新练习「{rec_node}」",
                    icon=":material/replay:",
                    key=f"retry_node_{subject}_{rec.get('id', idx)}_{idx}",
                    width="content",
                ):
                    st.session_state["pending_quiz_node"] = rec_node
                    st.session_state["pending_quiz_view"] = "在线自测"
                    st.rerun(scope="app")


def render_quiz_page_zyh(
    subject: str,
    nodes: list[dict[str, Any]],
    quiz_history: list[dict[str, Any]],
    db_connected: bool = False,
) -> None:
    """渲染知识点在线自测、AI 动态命题、SM-2 复习联动与可筛选错题本页面。"""
    node_count = len(nodes)
    render_page_header_zyh(
        title=f"AI 刷题与错题本 · {subject}",
        subtitle=f"当前学科共 {node_count} 个知识点，均配套精选专业题库；交卷后自动更新复习间隔与学习日程",
        icon=":material/quiz:",
        badges=[
            ("自动更新复习计划", ":material/sync:", "blue"),
            ("错题自动归档" if db_connected else "离线演示", ":material/history_edu:", "green" if db_connected else "orange"),
        ],
    )

    node_names = [n.get("name", "") for n in nodes] or ["默认知识点"]
    # 支持从看板或错题本「重新练习」跳转时自动选中目标知识点并一步切回在线自测
    pending_node = st.session_state.pop("pending_quiz_node", None)
    if pending_node and pending_node in node_names:
        st.session_state["quiz_node_select"] = pending_node
    elif st.session_state.get("quiz_node_select") not in node_names:
        st.session_state["quiz_node_select"] = node_names[0]

    pending_view = st.session_state.pop("pending_quiz_view", None)
    if pending_view in ("在线自测", "历史测验与错题本"):
        st.session_state["quiz_active_view"] = pending_view
    elif st.session_state.get("quiz_active_view") not in ("在线自测", "历史测验与错题本"):
        st.session_state["quiz_active_view"] = "在线自测"

    active_view = st.segmented_control(
        "刷题视图切换",
        options=["在线自测", "历史测验与错题本"],
        format_func=lambda v: f":material/edit_note: {v}" if v == "在线自测" else f":material/history_edu: {v}",
        required=True,
        label_visibility="collapsed",
        key="quiz_active_view",
    )

    if "generated_quizzes" not in st.session_state:
        st.session_state["generated_quizzes"] = {}
    if "last_quiz_results" not in st.session_state:
        st.session_state["last_quiz_results"] = {}

    if active_view == "在线自测":
        with st.container(border=True):
            col_sel, col_btn = st.columns([3.6, 1.4], vertical_alignment="bottom")
            with col_sel:
                selected_name = st.selectbox("选择要自测的知识点", node_names, key="quiz_node_select")
            selected_node = next((n for n in nodes if n.get("name") == selected_name), None)
            quiz_cache_key = f"{subject}::{selected_name}"

            with col_btn:
                if st.button(
                    "AI 生成本节新题",
                    icon=":material/auto_awesome:",
                    width="stretch",
                ):
                    with st.spinner("正在调用大模型出题并随机排列选项..."):
                        desc = str((selected_node or {}).get("description", ""))
                        q_pack = generate_node_quiz_zyh(
                            subject=subject,
                            node_name=selected_name,
                            node_desc=desc,
                            num_questions=3,
                            api_key=st.session_state.get("ai_api_key", ""),
                            base_url=st.session_state.get("ai_base_url", ""),
                            model=st.session_state.get("ai_model", ""),
                        )
                        st.session_state["generated_quizzes"][quiz_cache_key] = q_pack
                        st.session_state["last_quiz_results"].pop(quiz_cache_key, None)
                        ver_map = st.session_state.setdefault("quiz_gen_version", {})
                        ver_map[quiz_cache_key] = int(ver_map.get(quiz_cache_key, 0)) + 1

            if quiz_cache_key in st.session_state["generated_quizzes"]:
                pack = st.session_state["generated_quizzes"][quiz_cache_key]
                questions = pack.get("questions") or get_mock_sample_questions_zyh(selected_name, subject=subject)
                is_ai = pack.get("mode") == "ai"
                with st.container(horizontal=True, vertical_alignment="center"):
                    st.badge(
                        "AI 实时命题" if is_ai else "本地专业题库",
                        icon=":material/auto_awesome:" if is_ai else ":material/inventory_2:",
                        color="violet" if is_ai else "blue",
                    )
                    st.caption(pack.get("message", ""))
            else:
                questions = get_mock_sample_questions_zyh(selected_name, subject=subject)
                st.caption("当前展示本节精选专业练习题（提交答卷后显示逐题解析）；也可点击右侧让 AI 另出新题。")

        gen_ver = int(st.session_state.get("quiz_gen_version", {}).get(quiz_cache_key, 0))
        with st.form(key=f"quiz_form_{subject}_{selected_name}_v{gen_ver}"):
            user_answers: dict[int, str | None] = {}
            for q in questions:
                with st.container(border=True):
                    st.markdown(f":blue-badge[第 {q['id']} 题]  **{q['question']}**")
                    user_answers[q["id"]] = st.radio(
                        f"选择第 {q['id']} 题答案",
                        q["options"],
                        index=None,
                        key=f"q_opt_{subject}_{selected_name}_v{gen_ver}_{q['id']}",
                        label_visibility="collapsed",
                    )
            submitted = st.form_submit_button(
                "提交答卷并更新复习计划",
                icon=":material/send:",
                type="primary",
                width="stretch",
            )

        if submitted:
            unanswered = [q["id"] for q in questions if user_answers.get(q["id"]) is None]
            if unanswered:
                st.warning(
                    f"第 {', '.join(str(i) for i in unanswered)} 题尚未作答，请完成全部题目后再提交！",
                    icon=":material/warning:",
                )
            else:
                correct = sum(1 for q in questions if user_answers.get(q["id"]) == q["answer"])
                total = len(questions)
                rate = correct / total if total else 0.0
                wrong_details: list[dict[str, str]] = []
                for q in questions:
                    ans = str(user_answers.get(q["id"]) or "")
                    if ans != q["answer"]:
                        wrong_details.append(
                            {
                                "question": q["question"],
                                "your_answer": ans,
                                "answer": ans,
                                "correct_answer": q["answer"],
                                "explanation": q["explanation"],
                            }
                        )

                result_pack: dict[str, Any] = {
                    "correct": correct,
                    "total": total,
                    "rate": rate,
                    "questions": questions,
                    "user_answers": dict(user_answers),
                    "before": {},
                    "after": {},
                    "hint": "当前为离线演示模式，连接本地数据库后提交将自动更新复习计划。",
                    "replan_adjs": [],
                }

                if db_connected and selected_node and isinstance(selected_node.get("id"), int):
                    feedback = apply_quiz_and_update_zyh(
                        selected_node["id"], rate, total, correct, wrong_details
                    )
                    result_pack["before"] = feedback.get("before") or {}
                    result_pack["after"] = feedback.get("after") or {}
                    result_pack["hint"] = feedback.get("trigger_hint", "")

                    if result_pack["after"]:
                        daily_hrs = float(st.session_state.get("daily_hours", 2.0))
                        trig = (
                            "quiz_low"
                            if rate < QUIZ_WEAK_THRESHOLD
                            else ("quiz_high" if rate >= QUIZ_MASTERED_THRESHOLD else "quiz_review")
                        )
                        replan_res = trigger_dynamic_replan_zyh(subject, daily_hrs, trigger_reason=trig)
                        if replan_res.get("ok"):
                            adjs = [format_plan_reason_zyh(a) for a in (replan_res.get("adjustments") or [])]
                            st.session_state.setdefault("last_replan_adjustments", {})[subject] = adjs
                            result_pack["replan_adjs"] = adjs

                st.session_state["last_quiz_results"][quiz_cache_key] = result_pack

        if quiz_cache_key in st.session_state["last_quiz_results"]:
            render_quiz_result_panel_zyh(st.session_state["last_quiz_results"][quiz_cache_key])

    else:
        render_wrong_history_fragment_zyh(subject, node_names, quiz_history, db_connected)
