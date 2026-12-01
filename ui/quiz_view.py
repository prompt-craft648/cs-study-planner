# -*- coding: utf-8 -*-
"""
AI 刷题与错题本页面（赵殷昊维护）。
全链路打通 M3：提交答卷 -> 事务写入 quiz_records 并更新 SM-2 参数 -> 自动触发动态重排并展示调整原因。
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
from ui.styles import format_node_status_zyh


def render_quiz_page_zyh(
    subject: str,
    nodes: list[dict[str, Any]],
    quiz_history: list[dict[str, Any]],
    db_connected: bool = False,
) -> None:
    """渲染知识点在线自测、AI 命题、SM-2 真实反馈联动与错题本页面。"""
    st.subheader(f"AI 刷题与错题本 · {subject}")
    tab_quiz, tab_wrong = st.tabs(["在线自测与动态反馈", "历史测验与错题本"])

    if "generated_quizzes" not in st.session_state:
        st.session_state["generated_quizzes"] = {}

    with tab_quiz:
        node_names = [n.get("name", "") for n in nodes] or ["默认知识点"]
        col_sel, col_btn = st.columns([3.5, 1.5])
        with col_sel:
            selected_name = st.selectbox("选择要自测的知识点", node_names, key="quiz_node_select")
        selected_node = next((n for n in nodes if n.get("name") == selected_name), None)
        quiz_cache_key = f"{subject}::{selected_name}"

        with col_btn:
            st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
            if st.button("AI 生成本节新题", use_container_width=True):
                with st.spinner("正在命题中..."):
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
            mode_txt = "AI 实时命题" if pack.get("mode") == "ai" else "离线题库兜底"
            st.caption(f"当前试卷来源：`{mode_txt}` ｜ {pack.get('message', '')}")
        else:
            questions = get_mock_sample_questions_zyh(selected_name)
            st.caption("当前试卷来源：`默认基础练习`（点击右上角「AI 生成本节新题」可生成专属题目）")

        with st.form(key=f"quiz_form_{subject}_{selected_name}"):
            user_answers: dict[int, str] = {}
            for q in questions:
                st.markdown(f"**第 {q['id']} 题：{q['question']}**")
                user_answers[q["id"]] = st.radio(
                    f"选择第 {q['id']} 题答案",
                    q["options"],
                    key=f"q_opt_{subject}_{selected_name}_{q['id']}",
                    label_visibility="collapsed",
                )
            submitted = st.form_submit_button("提交答卷并触发 SM-2 与动态规划联动", type="primary")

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

            st.markdown(f"### 本次得分：**{correct}/{total}**（正确率 **{int(rate * 100)}%**）")
            if db_connected and selected_node and isinstance(selected_node.get("id"), int):
                feedback = apply_quiz_and_update_zyh(
                    selected_node["id"], rate, total, correct, wrong_details
                )
                before = feedback.get("before") or {}
                after = feedback.get("after") or {}
                hint = feedback.get("trigger_hint", "")

                if after:
                    if after.get("status") == "weak":
                        st.error(f"【M3 SM-2 真实反馈】{hint}")
                    elif after.get("status") == "mastered":
                        st.success(f"【M3 SM-2 真实反馈】{hint}")
                    else:
                        st.info(f"【M3 SM-2 真实反馈】{hint}")

                    m1, m2, m3, m4 = st.columns(4)
                    m1.metric(
                        "掌握状态",
                        format_node_status_zyh(after.get("status", "")),
                        f"原：{format_node_status_zyh(before.get('status', ''))}",
                    )
                    m2.metric(
                        "熟练度 (EF)",
                        f"{after.get('ef', 2.5):.2f}",
                        f"{round(float(after.get('ef', 2.5)) - float(before.get('ef', 2.5)), 2):+.2f}",
                    )
                    m3.metric(
                        "复习间隔",
                        f"{after.get('interval_days', 1)} 天",
                        f"原：{before.get('interval_days', 1)} 天",
                    )
                    m4.metric("下次复习日", str(after.get("next_review_date", "-")))

                    # 真实触发 M3 动态重排引擎
                    daily_hrs = float(st.session_state.get("daily_hours", 2.0))
                    trig = "quiz_low" if rate < 0.6 else ("quiz_high" if rate >= 0.85 else "quiz_review")
                    replan_res = trigger_dynamic_replan_zyh(subject, daily_hrs, trigger_reason=trig)
                    if replan_res.get("ok"):
                        adjs = replan_res.get("adjustments") or []
                        st.session_state.setdefault("last_replan_adjustments", {})[subject] = adjs
                        st.info("已根据本次测验自动触发动态重排：" + " ｜ ".join(adjs))
                else:
                    st.warning(hint or "未能更新 SM-2 参数，请检查数据库。")
            else:
                st.info("当前为离线模拟模式，连接 SQLite 数据库后提交将自动更新 SM-2 并重排日程。")

            for q in questions:
                is_ok = user_answers.get(q["id"]) == q["answer"]
                flag = "正确" if is_ok else f"错误（正确答案：{q['answer']}）"
                with st.expander(f"第 {q['id']} 题解析 · {flag}", expanded=not is_ok):
                    st.write(q["explanation"])

    with tab_wrong:
        latest_history = load_quiz_history_zyh(subject=subject) if db_connected else quiz_history
        if not latest_history:
            st.info("当前学科暂无历史测验记录。")
            return
        for rec in latest_history:
            score_pct = int(float(rec.get("score_rate", 0)) * 100)
            header = f"{rec.get('node_name', '')} ｜ 正确率 {score_pct}%（{rec.get('correct_count', 0)}/{rec.get('total_questions', 0)}）｜ {rec.get('created_at', '')}"
            with st.expander(header):
                wrongs = rec.get("wrong_details") or []
                if not wrongs:
                    st.write("本次测验全对，无错题！")
                for w in wrongs:
                    user_ans = w.get("your_answer") or w.get("answer", "")
                    st.markdown(f"- **题目**：{w.get('question', '')}")
                    st.markdown(f"  - 你的作答：`{user_ans}` ｜ 正确答案：`{w.get('correct_answer', '')}`")
                    st.caption(f"  - 解析：{w.get('explanation', '')}")
