# -*- coding: utf-8 -*-
"""
AI 刷题与错题本页面（赵殷昊维护）。
集成 AI 动态出题（含离线题库兜底）、即时判卷、quiz_records 持久化与错题本回顾。
"""

from typing import Any
import streamlit as st

from services.ai_helper import generate_node_quiz_zyh
from services.data_bridge import persist_quiz_attempt_zyh
from services.mock_provider import get_mock_sample_questions_zyh


def render_quiz_page_zyh(
    subject: str,
    nodes: list[dict[str, Any]],
    quiz_history: list[dict[str, Any]],
    db_connected: bool = False,
) -> None:
    """渲染知识点在线自测、AI 动态命题与错题本页面。"""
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
            submitted = st.form_submit_button("提交答卷并计算 SM-2 反馈", type="primary")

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
                rec_id = persist_quiz_attempt_zyh(
                    selected_node["id"], rate, total, correct, wrong_details
                )
                if rec_id > 0:
                    st.caption(f"测验记录已真实写入 SQLite 数据库（记录 ID={rec_id}），切至「历史测验与错题本」即可查看。")

            if rate < 0.6:
                st.error("【SM-2 联动预览】正确率低于 60%，复习间隔将重置为 1 天，节点标为薄弱并触发次日补弱重排！")
            elif rate >= 0.85:
                st.success("【SM-2 联动预览】表现优秀！熟练度因子上升，复习间隔自动拉长并加速后续学习进度。")
            else:
                st.info("【SM-2 联动预览】基本掌握，将按当前 SM-2 曲线安排下一次巩固复习。")

            for q in questions:
                is_ok = user_answers.get(q["id"]) == q["answer"]
                flag = "正确" if is_ok else f"错误（正确答案：{q['answer']}）"
                with st.expander(f"第 {q['id']} 题解析 · {flag}", expanded=not is_ok):
                    st.write(q["explanation"])

    with tab_wrong:
        if not quiz_history:
            st.info("当前学科暂无历史测验记录。")
            return
        for rec in quiz_history:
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
