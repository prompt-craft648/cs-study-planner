# -*- coding: utf-8 -*-
"""
AI 刷题、主动回忆闪卡、错题本与流式 AI 学习教练页面（赵殷昊维护）。
支持 4 大核心自测与辅导视图：
1. 在线自测（3/5 题可选、错题回炉专练、交卷后节点 SM-2 状态实时同步）；
2. 闪卡速记（Anki 主动回忆翻面 + SM-2 四档记忆评级直连写库）；
3. 历史测验与错题本（筛选、错题精编本下载、AI 错因剖析与可作答举一反三微测验）；
4. AI 学习教练（融合本学科图谱/遗忘/错题上下文，支持流式输出与离线学情诊断）。
所有自定义函数严格以 _zyh 结尾。
"""

from typing import Any
import streamlit as st

from services.ai_helper import (
    build_study_context_summary_zyh,
    explain_wrong_question_zyh,
    generate_node_quiz_zyh,
    shuffle_quiz_options_zyh,
    stream_ai_tutor_reply_zyh,
)
from services.data_bridge import (
    QUIZ_MASTERED_THRESHOLD,
    QUIZ_WEAK_THRESHOLD,
    apply_quiz_and_update_zyh,
    load_due_reviews_zyh,
    load_nodes_zyh,
    load_quiz_history_zyh,
    trigger_dynamic_replan_zyh,
)
from services.exporter import build_wrong_book_markdown_zyh
from services.mock_provider import get_mock_sample_questions_zyh
from ui.styles import (
    format_datetime_cn_zyh,
    format_node_status_zyh,
    format_plan_reason_zyh,
    render_flashcard_surface_zyh,
    render_page_header_zyh,
)


def extract_wrong_review_questions_zyh(
    subject: str,
    quiz_history: list[dict[str, Any]],
    filter_node: str = "全部知识点",
) -> list[dict[str, Any]]:
    """从历史测验记录中提取去重后的错题并补全 4 个选项，供错题回炉专练使用。"""
    seen_keys: set[tuple[str, str]] = set()
    extracted: list[dict[str, Any]] = []
    for rec in quiz_history or []:
        node_name = str(rec.get("node_name", "")).strip()
        if filter_node != "全部知识点" and node_name != filter_node:
            continue
        for w in rec.get("wrong_details") or []:
            stem = str(w.get("question", "")).strip()
            correct_ans = str(w.get("correct_answer", "")).strip()
            if not stem or not correct_ans:
                continue
            dedup_key = (node_name, stem)
            if dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)

            raw_opts = w.get("options")
            if isinstance(raw_opts, list) and len(raw_opts) >= 2 and correct_ans in raw_opts:
                opts = [str(o) for o in raw_opts]
                ans = correct_ans
                exp = str(w.get("explanation", "请结合核心原理复盘本题。"))
            else:
                bank_match = next(
                    (
                        bq
                        for bq in get_mock_sample_questions_zyh(node_name, subject=subject)
                        if str(bq.get("question", "")).strip() == stem
                    ),
                    None,
                )
                if bank_match is not None:
                    opts = list(bank_match["options"])
                    ans = str(bank_match["answer"])
                    exp = str(bank_match.get("explanation") or w.get("explanation", ""))
                else:
                    user_ans = str(w.get("your_answer") or w.get("answer") or "").strip()
                    candidates = [correct_ans]
                    if user_ans and user_ans != correct_ans:
                        candidates.append(user_ans)
                    for filler in (
                        "忽略前置条件直接套用默认结论",
                        "仅在局部特例下成立的错误推论",
                        "与核心定义相反的常见混淆说法",
                    ):
                        if len(candidates) >= 4:
                            break
                        if filler not in candidates:
                            candidates.append(filler)
                    letters = ["A", "B", "C", "D"]
                    opts = [f"{letters[i]}. {txt}" for i, txt in enumerate(candidates[:4])]
                    ans = opts[0]
                    exp = str(w.get("explanation") or "请结合教材核心概念复盘本题。")

            q_obj = shuffle_quiz_options_zyh(
                {
                    "id": len(extracted) + 1,
                    "question": stem,
                    "options": opts,
                    "answer": ans,
                    "explanation": exp,
                    "node_name": node_name,
                    "source_wrong": True,
                },
                seed_key=f"drill:{subject}:{node_name}:{stem[:24]}",
            )
            extracted.append(q_obj)
    return extracted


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


def render_wrong_history_body_zyh(
    subject: str,
    node_names: list[str],
    quiz_history: list[dict[str, Any]],
    db_connected: bool,
) -> None:
    """渲染历史测验与错题本筛选、只刷历史错题入口与 AI 逐题深度剖析面板。"""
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

    drill_qs = extract_wrong_review_questions_zyh(subject, filtered_history, filter_node=filter_node)
    info_col, exp_md_col, drill_col = st.columns([2.2, 1.3, 1.5], vertical_alignment="center")
    with info_col:
        st.caption(f"共匹配 **{len(filtered_history)}** 条测验记录（去重错题 **{len(drill_qs)}** 道）")
    with exp_md_col:
        st.download_button(
            label="导出错题本 (.md)",
            icon=":material/download:",
            data=lambda: build_wrong_book_markdown_zyh(subject, filtered_history).encode("utf-8"),
            file_name=f"{subject}_错题精编本.md",
            mime="text/markdown",
            disabled=not drill_qs,
            on_click="ignore",
            width="stretch",
        )
    with drill_col:
        if st.button(
            f"只刷历史错题（共 {len(drill_qs)} 道）",
            icon=":material/target:",
            type="primary",
            disabled=not drill_qs,
            width="stretch",
            key=f"start_wrong_drill_{subject}",
        ):
            st.session_state["wrong_drill_pack"] = {
                "subject": subject,
                "scope": filter_node,
                "questions": drill_qs,
            }
            st.session_state["last_wrong_drill_result"] = None
            st.session_state["pending_quiz_view"] = "在线自测"
            st.rerun()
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
            for w_idx, w in enumerate(wrongs):
                user_ans = w.get("your_answer") or w.get("answer", "")
                exp_key = f"{subject}::{rec.get('id', idx)}::{w_idx}"
                with st.container(border=True):
                    st.markdown(f"**题目**：{w.get('question', '')}")
                    st.markdown(f":red-badge[你的作答] {user_ans}")
                    st.markdown(f":green-badge[正确答案] {w.get('correct_answer', '')}")
                    if w.get("explanation"):
                        st.caption(f"解析：{w.get('explanation', '')}")

                    if st.button(
                        "AI 深度剖析与举一反三",
                        icon=":material/psychology:",
                        key=f"ai_explain_{subject}_{rec.get('id', idx)}_{w_idx}",
                        width="content",
                    ):
                        with st.spinner("正在剖析错因并生成同类巩固题..."):
                            exp_pack = explain_wrong_question_zyh(
                                subject=subject,
                                node_name=rec_node,
                                wrong_item=w,
                                api_key=st.session_state.get("ai_api_key", ""),
                                base_url=st.session_state.get("ai_base_url", ""),
                                model=st.session_state.get("ai_model", ""),
                            )
                            st.session_state.setdefault("wrong_ai_explanations", {})[exp_key] = exp_pack

                    cached_exp = st.session_state.get("wrong_ai_explanations", {}).get(exp_key)
                    if cached_exp:
                        is_ai_exp = cached_exp.get("mode") == "ai"
                        st.badge(
                            "AI 错因剖析" if is_ai_exp else "离线错因剖析",
                            icon=":material/auto_awesome:" if is_ai_exp else ":material/lightbulb:",
                            color="violet" if is_ai_exp else "blue",
                        )
                        st.markdown(f"- **失分根因**：{cached_exp.get('root_cause', '')}")
                        st.markdown(f"- **核心口诀**：{cached_exp.get('key_concept', '')}")
                        vq = cached_exp.get("variant_question")
                        if isinstance(vq, dict) and vq.get("question"):
                            with st.expander("举一反三微测验（独立作答并核对解析）", expanded=False):
                                st.markdown(f"**{vq.get('question', '')}**")
                                vq_opts = list(vq.get("options") or [])
                                vq_key = f"var_ans_{subject}_{rec.get('id', idx)}_{w_idx}"
                                vq_chk_key = f"var_checked_{subject}_{rec.get('id', idx)}_{w_idx}"
                                picked_v = st.radio(
                                    "选择举一反三答案",
                                    vq_opts,
                                    index=None,
                                    key=vq_key,
                                    label_visibility="collapsed",
                                )
                                if st.button(
                                    "核对本题答案",
                                    icon=":material/fact_check:",
                                    key=f"var_btn_{subject}_{rec.get('id', idx)}_{w_idx}",
                                    width="content",
                                ):
                                    if picked_v is None:
                                        st.warning("请先选择一个选项后再核对。", icon=":material/warning:")
                                    else:
                                        st.session_state[vq_chk_key] = picked_v
                                checked_val = st.session_state.get(vq_chk_key)
                                if checked_val is not None:
                                    if checked_val == vq.get("answer"):
                                        st.success(
                                            f"回答正确！解析：{vq.get('explanation', '')}",
                                            icon=":material/check_circle:",
                                        )
                                    else:
                                        st.error(
                                            f"回答有误（正确答案：{vq.get('answer', '')}）。解析：{vq.get('explanation', '')}",
                                            icon=":material/cancel:",
                                        )

            if rec_node in node_names:
                if st.button(
                    f"重新练习「{rec_node}」",
                    icon=":material/replay:",
                    key=f"retry_node_{subject}_{rec.get('id', idx)}_{idx}",
                    width="content",
                ):
                    st.session_state["pending_quiz_node"] = rec_node
                    st.session_state["pending_quiz_view"] = "在线自测"
                    st.rerun()


def build_flashcard_deck_zyh(
    subject: str,
    nodes: list[dict[str, Any]],
    due_nodes: list[dict[str, Any]] | None = None,
    only_urgent: bool = False,
) -> list[dict[str, Any]]:
    """按高危到期 > 薄弱 > 学习中 > 未开始 > 已掌握的优先级构建主动回忆闪卡卡组。"""
    due_map = {str(d.get("name", "")): d for d in (due_nodes or []) if d.get("name")}
    priority_rank = {"weak": 1, "learning": 2, "pending": 3, "mastered": 4}
    deck: list[dict[str, Any]] = []
    for n in nodes or []:
        name = str(n.get("name", "")).strip()
        if not name:
            continue
        status = str(n.get("status", "pending"))
        is_due = name in due_map
        if only_urgent and not (is_due or status in ("weak", "learning")):
            continue
        qs = get_mock_sample_questions_zyh(name, subject=subject)
        sample_q = qs[0] if qs else {}
        due_ret = due_map[name].get("current_retention") if is_due else None
        deck.append(
            {
                "node": n,
                "name": name,
                "status": status,
                "is_due": is_due,
                "retention": due_ret,
                "prompt": sample_q.get("question") or f"请用自己的话复述「{name}」的核心原理与工程应用场景。",
                "answer": sample_q.get("answer") or str(n.get("description", "")),
                "explanation": sample_q.get("explanation") or str(n.get("description", "")),
                "description": str(n.get("description", "")),
                "prereqs": "、".join(n.get("prerequisites") or []) or "起始基础节点",
                "sort_key": (
                    0 if is_due else 1,
                    priority_rank.get(status, 3),
                    float(due_ret) if due_ret is not None else 101.0,
                ),
            }
        )
    deck.sort(key=lambda item: item["sort_key"])
    return deck


def render_flashcard_mode_body_zyh(
    subject: str,
    nodes: list[dict[str, Any]],
    db_connected: bool,
) -> None:
    """渲染 Anki 风格主动回忆闪卡与 SM-2 四档记忆自评工作台，评级后实时更新间隔与重排日程。"""
    due_nodes = load_due_reviews_zyh(subject) if db_connected else []
    top_l, top_r = st.columns([3.0, 1.5], vertical_alignment="center")
    with top_l:
        st.caption("主动回忆训练：先尝试在脑中复述答案，翻转核对后按记忆清晰度评级，系统自动更新 SM-2 复习间隔。")
    with top_r:
        only_urgent = st.toggle(
            "仅复薄弱与待复习",
            value=False,
            key=f"fc_only_urgent_{subject}",
        )

    deck = build_flashcard_deck_zyh(subject, nodes, due_nodes=due_nodes, only_urgent=only_urgent)
    if not deck:
        st.success("当前筛选范围内没有急需复习的闪卡！可关闭开关浏览全学科知识卡片。", icon=":material/verified:")
        return

    idx_key = f"fc_cursor_{subject}_{int(only_urgent)}"
    flip_key = f"fc_flipped_{subject}"
    cur_idx = int(st.session_state.get(idx_key, 0)) % len(deck)
    card = deck[cur_idx]
    node = card["node"]
    st.progress(
        (cur_idx + 1) / len(deck),
        text=f"闪卡进度：第 {cur_idx + 1} / {len(deck)} 张 · 当前节点「{card['name']}」",
    )

    ret_hint = f" ｜ 当前保留率 {card['retention']}%" if card["retention"] is not None else ""
    ef_val = round(float(node.get("ef", 2.5)), 2)
    iv_val = int(node.get("interval_days", 1))
    kicker = (
        f"🔥 高危待复习 · {card['name']}"
        if card["is_due"]
        else f"知识点闪卡 · {format_node_status_zyh(card['status'])}"
    )
    render_flashcard_surface_zyh(
        kicker=kicker,
        title=card["name"],
        body=str(card["prompt"]),
        meta=f"前置依赖：{card['prereqs']} ｜ 难度 {'★' * int(node.get('difficulty', 1) or 1)} ｜ EF {ef_val:.2f} ｜ 当前间隔 {iv_val} 天{ret_hint}",
    )

    is_flipped = bool(st.session_state.get(flip_key, False))
    nav_prev, nav_flip, nav_next = st.columns([1.0, 2.2, 1.0], gap="small")
    with nav_prev:
        if st.button("上一张", icon=":material/arrow_back:", width="stretch", key=f"fc_prev_{subject}"):
            st.session_state[idx_key] = (cur_idx - 1) % len(deck)
            st.session_state[flip_key] = False
            st.rerun()
    with nav_flip:
        flip_lbl = "收起参考答案" if is_flipped else "翻转查看核心要点与解析"
        if st.button(
            flip_lbl,
            icon=":material/flip:",
            type="primary" if not is_flipped else "secondary",
            width="stretch",
            key=f"fc_flip_{subject}",
        ):
            st.session_state[flip_key] = not is_flipped
            st.rerun()
    with nav_next:
        if st.button("下一张", icon=":material/arrow_forward:", width="stretch", key=f"fc_next_{subject}"):
            st.session_state[idx_key] = (cur_idx + 1) % len(deck)
            st.session_state[flip_key] = False
            st.rerun()

    if is_flipped:
        with st.container(border=True):
            st.markdown("##### :material/lightbulb: 核心要点与参考解析")
            st.markdown(f"- **参考结论**：{card['answer']}")
            if card["explanation"] and card["explanation"] != card["answer"]:
                st.markdown(f"- **原理剖析**：{card['explanation']}")
            if card["description"]:
                st.caption(f"知识大纲要求：{card['description']}")

            st.space("small")
            st.caption("请诚实评估你的回忆清晰度（提交后即时更新 SM-2 参数并跳转下一张）：")
            ratings = [
                ("完全忘了", 0.0, ":material/sentiment_very_dissatisfied:", "次日重学补弱"),
                ("模糊记错", 0.4, ":material/sentiment_dissatisfied:", "间隔重置 1 天"),
                ("勉强想起", 0.75, ":material/sentiment_satisfied:", "稳步延长间隔"),
                ("秒答掌握", 1.0, ":material/sentiment_very_satisfied:", "高分加速推进"),
            ]
            r_cols = st.columns(4, gap="small")
            for col, (r_label, r_score, r_icon, r_sub) in zip(r_cols, ratings):
                with col:
                    if st.button(
                        f"{r_label}\n({int(r_score * 100)}%)",
                        icon=r_icon,
                        help=r_sub,
                        width="stretch",
                        key=f"fc_rate_{subject}_{card['name']}_{int(r_score * 100)}",
                    ):
                        mastered_changed = False
                        if db_connected and isinstance(node.get("id"), int):
                            wrong_list = (
                                [
                                    {
                                        "question": str(card["prompt"]),
                                        "your_answer": f"闪卡自评：{r_label}",
                                        "answer": f"闪卡自评：{r_label}",
                                        "correct_answer": str(card["answer"]),
                                        "explanation": str(card["explanation"]),
                                    }
                                ]
                                if r_score < QUIZ_WEAK_THRESHOLD
                                else []
                            )
                            fb = apply_quiz_and_update_zyh(
                                int(node["id"]),
                                r_score,
                                1,
                                1 if r_score >= QUIZ_WEAK_THRESHOLD else 0,
                                wrong_list,
                            )
                            before_st = (fb.get("before") or {}).get("status")
                            after_obj = fb.get("after") or {}
                            if after_obj:
                                mastered_changed = (before_st == "mastered") != (after_obj.get("status") == "mastered")
                                trig = (
                                    "quiz_low"
                                    if r_score < QUIZ_WEAK_THRESHOLD
                                    else ("quiz_high" if r_score >= QUIZ_MASTERED_THRESHOLD else "quiz_review")
                                )
                                trigger_dynamic_replan_zyh(
                                    subject,
                                    float(st.session_state.get("daily_hours", 2.0)),
                                    trigger_reason=trig,
                                )
                                st.toast(
                                    f"已记录「{card['name']}」{r_label} · EF→{after_obj.get('ef', 2.5):.2f}，下次复习 {after_obj.get('next_review_date', '-')}",
                                    icon=":material/check_circle:",
                                )
                        else:
                            st.toast("离线演示模式已切至下一张闪卡。", icon=":material/info:")

                        st.session_state[idx_key] = (cur_idx + 1) % max(1, len(deck))
                        st.session_state[flip_key] = False
                        if mastered_changed:
                            st.rerun(scope="app")
                        else:
                            st.rerun()


def render_ai_tutor_body_zyh(
    subject: str,
    nodes: list[dict[str, Any]],
    quiz_history: list[dict[str, Any]],
    db_connected: bool,
) -> None:
    """渲染流式学情感知 AI 学习教练对话面板，支持推荐提问芯片、思考状态与离线数据驱动答疑。"""
    due_nodes = load_due_reviews_zyh(subject) if db_connected else []
    chats_map = st.session_state.setdefault("ai_tutor_chats", {})
    messages: list[dict[str, str]] = chats_map.setdefault(subject, [])

    hdr_l, hdr_r = st.columns([3.8, 1.2], vertical_alignment="center")
    with hdr_l:
        st.caption(
            f"已自动挂载《{subject}》实时知识图谱（{len(nodes)} 节点）、待复习预警（{len(due_nodes)} 项）与历史错题作为问答上下文。"
        )
    with hdr_r:
        if st.button("清空本学科对话", icon=":material/delete_sweep:", width="stretch", key=f"tutor_clear_{subject}"):
            chats_map[subject] = []
            st.rerun()

    suggestions_map = {
        ":blue[:material/radar:] 诊断当前最薄弱环节": f"请结合我《{subject}》目前的知识图谱与错题记录，精准诊断我最薄弱的环节并给出突破顺序。",
        ":green[:material/schedule:] 制定今晚 1 小时冲刺方案": f"今晚我有 1 小时学习《{subject}》，请按我的待复习预警与前置依赖安排一份精确到分钟的复习方案。",
        ":violet[:material/psychology:] 费曼法讲透核心难点": f"请用通俗易懂的费曼学习法和生活类比，帮我讲透《{subject}》中我当前最需要攻克的核心知识点。",
        ":orange[:material/code:] 给我 1 道面试级实战思考题": f"围绕《{subject}》我当前的薄弱或学习中节点，出 1 道工科面试/期末大题级别的实战思考题并提示解题思路。",
    }

    chat_box = st.container(height=400, border=True)
    with chat_box:
        if not messages:
            with st.chat_message("assistant", avatar=":material/school:"):
                st.markdown(
                    f"你好！我是你的 **《{subject}》专属 AI 学习教练**。\n\n"
                    "我已同步你的知识图谱掌握状态、SM-2 遗忘预警与错题本。你可以直接点击下方快捷问题，或在底部输入框向我提问任何概念、报错或复习策略。"
                )
        for msg in messages:
            avatar = ":material/school:" if msg["role"] == "assistant" else ":material/person:"
            with st.chat_message(msg["role"], avatar=avatar):
                st.markdown(msg["content"])

    prompt = st.chat_input(
        f"向《{subject}》学习教练提问（例如：怎么彻底分清前置概念？今晚先复哪一节？）",
        submit_mode="stop",
        key=f"tutor_chat_input_{subject}",
    )

    if not messages:
        sug_slot = st.empty()
        picked_chip = sug_slot.pills(
            "推荐提问",
            options=list(suggestions_map.keys()),
            label_visibility="collapsed",
            key=f"tutor_sug_pills_{subject}",
        )
        if picked_chip:
            prompt = suggestions_map[picked_chip]
        if prompt:
            sug_slot.empty()

    if prompt and str(prompt).strip():
        user_text = str(prompt).strip()
        history_snapshot = list(messages)
        messages.append({"role": "user", "content": user_text})
        with chat_box:
            with st.chat_message("user", avatar=":material/person:"):
                st.markdown(user_text)
            with st.chat_message("assistant", avatar=":material/school:"):
                with st.status(":shimmer[正在融合本学科图谱、遗忘曲线与错题上下文...]", type="compact") as status:
                    ctx_preview = build_study_context_summary_zyh(subject, nodes, due_nodes, quiz_history)
                    st.caption(ctx_preview)
                    mode, stream_iter = stream_ai_tutor_reply_zyh(
                        user_message=user_text,
                        subject=subject,
                        nodes=nodes,
                        due_nodes=due_nodes,
                        quiz_history=quiz_history,
                        chat_history=history_snapshot,
                        api_key=st.session_state.get("ai_api_key", ""),
                        base_url=st.session_state.get("ai_base_url", ""),
                        model=st.session_state.get("ai_model", ""),
                    )
                    mode_lbl = "已融合本学科实时学情（AI 实时流式）" if mode == "ai" else "已融合本学科实时学情（离线学情教练）"
                    status.update(label=mode_lbl, state="complete")
                full_reply = st.write_stream(stream_iter)
        messages.append({"role": "assistant", "content": str(full_reply)})


@st.fragment
def render_quiz_workspace_fragment_zyh(
    subject: str,
    nodes: list[dict[str, Any]],
    quiz_history: list[dict[str, Any]],
    db_connected: bool = False,
) -> None:
    """局部刷新工作区：在线自测、闪卡速记、错题本与流式 AI 教练间秒切，交卷后节点状态毫秒级原地刷新。"""
    live_nodes = load_nodes_zyh(subject) if db_connected else nodes
    live_history = load_quiz_history_zyh(subject=subject) if db_connected else quiz_history
    node_names = [n.get("name", "") for n in live_nodes] or ["默认知识点"]

    pending_node = st.session_state.pop("pending_quiz_node", None)
    if pending_node and pending_node in node_names:
        st.session_state["quiz_node_select"] = pending_node
    elif st.session_state.get("quiz_node_select") not in node_names:
        st.session_state["quiz_node_select"] = node_names[0]

    valid_views = ("在线自测", "闪卡速记", "历史测验与错题本", "AI 学习教练")
    pending_view = st.session_state.pop("pending_quiz_view", None)
    if pending_view in valid_views:
        st.session_state["quiz_active_view"] = pending_view
    elif st.session_state.get("quiz_active_view") not in valid_views:
        st.session_state["quiz_active_view"] = "在线自测"

    view_icons = {
        "在线自测": ":material/edit_note: 在线自测",
        "闪卡速记": ":material/style: 闪卡速记",
        "历史测验与错题本": ":material/history_edu: 历史测验与错题本",
        "AI 学习教练": ":material/forum: AI 学习教练",
    }
    active_view = st.segmented_control(
        "刷题视图切换",
        options=list(valid_views),
        format_func=lambda v: view_icons.get(v, v),
        required=True,
        label_visibility="collapsed",
        key="quiz_active_view",
    )

    if "generated_quizzes" not in st.session_state:
        st.session_state["generated_quizzes"] = {}
    if "last_quiz_results" not in st.session_state:
        st.session_state["last_quiz_results"] = {}

    if active_view == "闪卡速记":
        render_flashcard_mode_body_zyh(subject, live_nodes, db_connected)
        return

    if active_view == "AI 学习教练":
        render_ai_tutor_body_zyh(subject, live_nodes, live_history, db_connected)
        return

    if active_view == "在线自测":
        drill_pack = st.session_state.get("wrong_drill_pack")
        if isinstance(drill_pack, dict) and drill_pack.get("subject") == subject and drill_pack.get("questions"):
            drill_qs = drill_pack["questions"]
            scope_txt = drill_pack.get("scope", "全部知识点")
            with st.container(border=True):
                d_info, d_exit = st.columns([3.6, 1.3], vertical_alignment="center")
                with d_info:
                    st.markdown(
                        f":orange-badge[:material/target: 错题回炉专练模式]  "
                        f"范围：**{scope_txt}** · 共 **{len(drill_qs)}** 道历史错题"
                    )
                with d_exit:
                    if st.button("退出错题专练", icon=":material/close:", width="stretch", key=f"exit_drill_{subject}"):
                        st.session_state.pop("wrong_drill_pack", None)
                        st.session_state.pop("last_wrong_drill_result", None)
                        st.rerun()

            with st.form(key=f"wrong_drill_form_{subject}_{len(drill_qs)}"):
                drill_answers: dict[int, str | None] = {}
                for q in drill_qs:
                    with st.container(border=True):
                        st.markdown(
                            f":orange-badge[错题 #{q['id']}] :gray-badge[{q.get('node_name', '')}]  **{q['question']}**"
                        )
                        drill_answers[q["id"]] = st.radio(
                            f"选择错题 {q['id']} 答案",
                            q["options"],
                            index=None,
                            key=f"drill_opt_{subject}_{q['id']}",
                            label_visibility="collapsed",
                        )
                drill_submit = st.form_submit_button(
                    "提交错题重练答卷",
                    icon=":material/check_circle:",
                    type="primary",
                    width="stretch",
                )

            if drill_submit:
                unanswered = [q["id"] for q in drill_qs if drill_answers.get(q["id"]) is None]
                if unanswered:
                    st.warning(
                        f"第 {', '.join(str(i) for i in unanswered)} 题尚未作答，请完成全部题目后再提交！",
                        icon=":material/warning:",
                    )
                else:
                    correct = sum(1 for q in drill_qs if drill_answers.get(q["id"]) == q["answer"])
                    total = len(drill_qs)
                    rate = correct / total if total else 0.0
                    still_wrong = [
                        {
                            "question": q["question"],
                            "options": list(q["options"]),
                            "your_answer": str(drill_answers.get(q["id"]) or ""),
                            "answer": str(drill_answers.get(q["id"]) or ""),
                            "correct_answer": q["answer"],
                            "explanation": q["explanation"],
                        }
                        for q in drill_qs
                        if drill_answers.get(q["id"]) != q["answer"]
                    ]
                    drill_res_pack: dict[str, Any] = {
                        "correct": correct,
                        "total": total,
                        "rate": rate,
                        "questions": drill_qs,
                        "user_answers": dict(drill_answers),
                        "before": {},
                        "after": {},
                        "hint": f"已消灭 {correct} / {total} 道历史错题（消灭率 {int(round(rate * 100))}%）！",
                        "replan_adjs": [],
                    }
                    distinct_nodes = {str(q.get("node_name", "")) for q in drill_qs if q.get("node_name")}
                    if db_connected and len(distinct_nodes) == 1:
                        only_name = next(iter(distinct_nodes))
                        only_node = next((n for n in live_nodes if n.get("name") == only_name), None)
                        if only_node and isinstance(only_node.get("id"), int):
                            fb = apply_quiz_and_update_zyh(only_node["id"], rate, total, correct, still_wrong)
                            drill_res_pack["before"] = fb.get("before") or {}
                            drill_res_pack["after"] = fb.get("after") or {}
                            if fb.get("trigger_hint"):
                                drill_res_pack["hint"] += f" ｜ {fb['trigger_hint']}"
                            if drill_res_pack["after"]:
                                trig = (
                                    "quiz_low"
                                    if rate < QUIZ_WEAK_THRESHOLD
                                    else ("quiz_high" if rate >= QUIZ_MASTERED_THRESHOLD else "quiz_review")
                                )
                                replan_res = trigger_dynamic_replan_zyh(
                                    subject, float(st.session_state.get("daily_hours", 2.0)), trigger_reason=trig
                                )
                                if replan_res.get("ok"):
                                    drill_res_pack["replan_adjs"] = [
                                        format_plan_reason_zyh(a) for a in (replan_res.get("adjustments") or [])
                                    ]
                    st.session_state["last_wrong_drill_result"] = drill_res_pack
                    if rate >= 1.0:
                        st.balloons()

            if st.session_state.get("last_wrong_drill_result"):
                render_quiz_result_panel_zyh(st.session_state["last_wrong_drill_result"])
            return

        with st.container(border=True):
            col_sel, col_cnt, col_btn = st.columns([2.8, 1.1, 1.3], vertical_alignment="bottom")
            with col_sel:
                selected_name = st.selectbox("选择要自测的知识点", node_names, key="quiz_node_select")
            with col_cnt:
                q_count_label = st.segmented_control(
                    "AI 出题题量",
                    options=["3 题", "5 题"],
                    default="3 题",
                    required=True,
                    width="stretch",
                    key=f"quiz_num_ctrl_{subject}",
                )
            req_num = 5 if q_count_label == "5 题" else 3
            selected_node = next((n for n in live_nodes if n.get("name") == selected_name), None)
            quiz_cache_key = f"{subject}::{selected_name}"

            with col_btn:
                if st.button(
                    "AI 生成新题",
                    icon=":material/auto_awesome:",
                    width="stretch",
                ):
                    with st.spinner("正在调用大模型出题并随机排列选项..."):
                        desc = str((selected_node or {}).get("description", ""))
                        q_pack = generate_node_quiz_zyh(
                            subject=subject,
                            node_name=selected_name,
                            node_desc=desc,
                            num_questions=req_num,
                            api_key=st.session_state.get("ai_api_key", ""),
                            base_url=st.session_state.get("ai_base_url", ""),
                            model=st.session_state.get("ai_model", ""),
                        )
                        st.session_state["generated_quizzes"][quiz_cache_key] = q_pack
                        st.session_state["last_quiz_results"].pop(quiz_cache_key, None)
                        ver_map = st.session_state.setdefault("quiz_gen_version", {})
                        ver_map[quiz_cache_key] = int(ver_map.get(quiz_cache_key, 0)) + 1

            if selected_node:
                n_status = str(selected_node.get("status", "pending"))
                st_color = {"mastered": "green", "weak": "red", "learning": "blue"}.get(n_status, "gray")
                ef_val = round(float(selected_node.get("ef", 2.5)), 2)
                next_rev = selected_node.get("next_review_date") or "尚未开始"
                last_pct = int(round(float(selected_node.get("last_score", 0)) * 100))
                score_txt = f"{last_pct}%" if selected_node.get("last_reviewed_at") else "待首测"
                with st.container(horizontal=True, vertical_alignment="center"):
                    st.badge(f"当前状态：{format_node_status_zyh(n_status)}", color=st_color)
                    st.badge(f"上次正确率：{score_txt}", color="gray")
                    st.badge(f"熟练度 EF：{ef_val:.2f}", color="gray")
                    st.badge(f"下次复习：{next_rev}", color="gray")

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
                st.caption("当前展示本节精选专业练习题（提交答卷后显示逐题解析）；也可点击右侧让 AI 另出 3~5 道新题。")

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
                wrong_details: list[dict[str, Any]] = []
                for q in questions:
                    ans = str(user_answers.get(q["id"]) or "")
                    if ans != q["answer"]:
                        wrong_details.append(
                            {
                                "question": q["question"],
                                "options": list(q["options"]),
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

                mastered_changed = False
                if db_connected and selected_node and isinstance(selected_node.get("id"), int):
                    feedback = apply_quiz_and_update_zyh(
                        selected_node["id"], rate, total, correct, wrong_details
                    )
                    result_pack["before"] = feedback.get("before") or {}
                    result_pack["after"] = feedback.get("after") or {}
                    result_pack["hint"] = feedback.get("trigger_hint", "")
                    mastered_changed = (
                        (result_pack["before"].get("status") == "mastered")
                        != (result_pack["after"].get("status") == "mastered")
                    )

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
                if rate >= 1.0:
                    st.balloons()
                if mastered_changed:
                    st.rerun(scope="app")

        if quiz_cache_key in st.session_state["last_quiz_results"]:
            render_quiz_result_panel_zyh(st.session_state["last_quiz_results"][quiz_cache_key])

    else:
        render_wrong_history_body_zyh(subject, node_names, live_history, db_connected)


def render_quiz_page_zyh(
    subject: str,
    nodes: list[dict[str, Any]],
    quiz_history: list[dict[str, Any]],
    db_connected: bool = False,
) -> None:
    """渲染知识点在线自测、主动回忆闪卡、AI 学习教练与可筛选错题本页面。"""
    node_count = len(nodes)
    render_page_header_zyh(
        title=f"AI 刷题、闪卡与教练 · {subject}",
        subtitle=f"当前学科共 {node_count} 个知识点，支持在线自测、SM-2 主动回忆闪卡、错题精编导出与流式 AI 教练答疑",
        icon=":material/quiz:",
        badges=[
            ("刷题 + 闪卡双引擎", ":material/style:", "blue"),
            ("流式 AI 学习教练" if db_connected else "离线演示", ":material/forum:", "violet" if db_connected else "orange"),
        ],
    )
    render_quiz_workspace_fragment_zyh(subject, nodes, quiz_history, db_connected=db_connected)
