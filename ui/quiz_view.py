# -*- coding: utf-8 -*-
"""
AI 刷题与错题本页面（赵殷昊维护）。
提供清爽卡片式命题与自测体验、SM-2 前后对比指标卡、自动触发 M3 动态重排与错题本复盘。
所有自定义函数严格以 _zyh 结尾。
"""

from typing import Any
import streamlit as st

from services.ai_helper import generate_node_quiz_zyh
from services.data_bridge import (
    apply_quiz_and_update_zyh,
    load_quiz_history_zyh,
    trigger_dynamic_replan_zyh,
)
from services.mock_provider import get_mock_sample_questions_zyh
from ui.styles import format_node_status_zyh, render_page_header_zyh


def render_quiz_page_zyh(
    subject: str,
    nodes: list[dict[str, Any]],
    quiz_history: list[dict[str, Any]],
    db_connected: bool = False,
) -> None:
    """渲染知识点在线自测、AI 动态命题、SM-2 真实反馈联动与错题本页面。"""
    render_page_header_zyh(
        title=f"AI 刷题与错题本 · {subject}",
        subtitle="围绕指定知识点实时出题自测，提交后自动更新 SM-2 记忆曲线并重排学习日程",
        icon=":material/quiz:",
        badges=[
            ("SM-2 自动联动", ":material/sync:", "blue"),
            ("错题持久化" if db_connected else "离线模拟", ":material/history_edu:", "green" if db_connected else "orange"),
        ],
    )

    tab_quiz, tab_wrong = st.tabs([":material/edit_note: 在线自测与动态反馈", ":material/history_edu: 历史测验与错题本"])

    if "generated_quizzes" not in st.session_state:
        st.session_state["generated_quizzes"] = {}

    with tab_quiz:
        node_names = [n.get("name", "") for n in nodes] or ["默认知识点"]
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
                    with st.spinner("正在调用大模型命题..."):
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

            if quiz_cache_key in st.session_state["generated_quizzes"]:
                pack = st.session_state["generated_quizzes"][quiz_cache_key]
                questions = pack.get("questions") or get_mock_sample_questions_zyh(selected_name)
                is_ai = pack.get("mode") == "ai"
                with st.container(horizontal=True, vertical_alignment="center"):
                    st.badge(
                        "AI 实时命题" if is_ai else "离线题库兜底",
                        icon=":material/auto_awesome:" if is_ai else ":material/inventory_2:",
                        color="violet" if is_ai else "blue",
                    )
                    st.caption(pack.get("message", ""))
            else:
                questions = get_mock_sample_questions_zyh(selected_name)
                st.caption("当前展示基础练习题；点击右侧「AI 生成本节新题」可生成针对本节点的专属考题。")

        with st.form(key=f"quiz_form_{subject}_{selected_name}"):
            user_answers: dict[int, str] = {}
            for q in questions:
                with st.container(border=True):
                    st.markdown(f":blue-badge[第 {q['id']} 题]  **{q['question']}**")
                    user_answers[q["id"]] = st.radio(
                        f"选择第 {q['id']} 题答案",
                        q["options"],
                        key=f"q_opt_{subject}_{selected_name}_{q['id']}",
                        label_visibility="collapsed",
                    )
            submitted = st.form_submit_button(
                "提交答卷并触发 SM-2 与动态规划联动",
                icon=":material/send:",
                type="primary",
                width="stretch",
            )

        if submitted:
            correct = sum(1 for q in questions if user_answers.get(q["id"]) == q["answer"])
            total = len(questions)
            rate = correct / total if total else 0.0
            wrong_details: list[dict[str, str]] = []
            for q in questions:
                ans = user_answers.get(q["id"], "")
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

            st.subheader(f"本次自测结果：{correct} / {total}（正确率 {int(rate * 100)}%）", icon=":material/fact_check:")
            if db_connected and selected_node and isinstance(selected_node.get("id"), int):
                feedback = apply_quiz_and_update_zyh(
                    selected_node["id"], rate, total, correct, wrong_details
                )
                before = feedback.get("before") or {}
                after = feedback.get("after") or {}
                hint = feedback.get("trigger_hint", "")

                if after:
                    if after.get("status") == "weak":
                        st.error(hint, title="M3 SM-2 真实反馈", icon=":material/warning:")
                    elif after.get("status") == "mastered":
                        st.success(hint, title="M3 SM-2 真实反馈", icon=":material/emoji_events:")
                    else:
                        st.info(hint, title="M3 SM-2 真实反馈", icon=":material/update:")

                    with st.grid(4, gap="small"):
                        st.metric(
                            "掌握状态",
                            format_node_status_zyh(after.get("status", "")),
                            delta=f"原：{format_node_status_zyh(before.get('status', ''))}",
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
                            border=True,
                            height="stretch",
                        )
                        st.metric(
                            "下次复习日",
                            str(after.get("next_review_date", "-")),
                            delta="已同步写库",
                            border=True,
                            height="stretch",
                        )

                    daily_hrs = float(st.session_state.get("daily_hours", 2.0))
                    trig = "quiz_low" if rate < 0.6 else ("quiz_high" if rate >= 0.85 else "quiz_review")
                    replan_res = trigger_dynamic_replan_zyh(subject, daily_hrs, trigger_reason=trig)
                    if replan_res.get("ok"):
                        adjs = replan_res.get("adjustments") or []
                        st.session_state.setdefault("last_replan_adjustments", {})[subject] = adjs
                        st.info(" ｜ ".join(adjs), title="已自动联动重排学习日程", icon=":material/auto_fix_high:")
                else:
                    st.warning(hint or "未能更新 SM-2 参数，请检查数据库。", icon=":material/warning:")
            else:
                st.caption("当前为离线模拟模式，连接 SQLite 数据库后提交将自动更新 SM-2 并重排日程。")

            for q in questions:
                is_ok = user_answers.get(q["id"]) == q["answer"]
                flag = "回答正确" if is_ok else f"答错了（正确：{q['answer']}）"
                icon_q = ":material/check_circle:" if is_ok else ":material/cancel:"
                with st.expander(f"第 {q['id']} 题解析 · {flag}", icon=icon_q, expanded=not is_ok):
                    st.write(q["explanation"])

    with tab_wrong:
        latest_history = load_quiz_history_zyh(subject=subject) if db_connected else quiz_history
        if not latest_history:
            st.caption("当前学科暂无历史测验记录。")
            return
        for rec in latest_history:
            score_pct = int(float(rec.get("score_rate", 0)) * 100)
            icon_r = ":material/check_circle:" if score_pct >= 80 else (":material/error:" if score_pct < 60 else ":material/info:")
            header = f"{rec.get('node_name', '')} ｜ 正确率 {score_pct}%（{rec.get('correct_count', 0)}/{rec.get('total_questions', 0)}）｜ {rec.get('created_at', '')}"
            with st.expander(header, icon=icon_r):
                wrongs = rec.get("wrong_details") or []
                if not wrongs:
                    st.success("本次测验全对，无错题记录。", icon=":material/thumb_up:")
                for w in wrongs:
                    user_ans = w.get("your_answer") or w.get("answer", "")
                    with st.container(border=True):
                        st.markdown(f"**题目**：{w.get('question', '')}")
                        st.markdown(f":red-badge[你的作答] {user_ans}    :green-badge[正确答案] {w.get('correct_answer', '')}")
                        if w.get("explanation"):
                            st.caption(f"解析：{w.get('explanation', '')}")
