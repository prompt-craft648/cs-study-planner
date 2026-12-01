# -*- coding: utf-8 -*-
"""
学情总览看板页面（赵殷昊维护）。
接入 M3 真实 SM-2 遗忘曲线与高危待复习预警、M2 学情驱动推荐及测验正确率趋势图。
"""

from typing import Any
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from services.data_bridge import (
    load_due_reviews_zyh,
    load_recommended_resources_zyh,
    load_retention_curve_zyh,
)
from ui.styles import format_node_status_zyh


def build_retention_figure_zyh(nodes: list[dict[str, Any]]) -> go.Figure:
    """调用 M3 真实 SM-2 衰减模型绘制已学知识点未来 14 天记忆保留率折线图。"""
    fig = go.Figure()
    active_nodes = [n for n in nodes if n.get("status") != "pending"]
    if not active_nodes:
        active_nodes = nodes[:2]

    status_styles = {
        "mastered": ("#16a34a", "solid"),
        "learning": ("#2563eb", "solid"),
        "weak": ("#dc2626", "dash"),
        "pending": ("#94a3b8", "dot"),
    }

    for node in active_nodes[:5]:
        try:
            ef = float(node.get("ef", 2.5))
            interval = int(node.get("interval_days", 1))
            status = str(node.get("status", "learning"))
            curve = load_retention_curve_zyh(ef=ef, interval_days=interval, days_ahead=14)
            color, dash = status_styles.get(status, ("#2563eb", "solid"))
            fig.add_trace(
                go.Scatter(
                    x=[pt["day"] for pt in curve],
                    y=[pt["retention"] for pt in curve],
                    mode="lines+markers",
                    line=dict(color=color, width=2.5, dash=dash),
                    name=f"{node.get('name', '知识点')}（{format_node_status_zyh(status)} · EF={ef:.2f}）",
                )
            )
        except (TypeError, ValueError):
            continue

    fig.add_hline(
        y=70,
        line_dash="dash",
        line_color="#dc2626",
        annotation_text="70% 复习警戒线（低于此线自动催学）",
        annotation_position="top right",
    )
    fig.update_layout(
        title="未来 14 天知识点记忆保留率预测曲线（真实 SM-2 模型）",
        xaxis_title="距上次复习天数 (天)",
        yaxis_title="记忆保留率 (%)",
        yaxis_range=[0, 105],
        height=370,
        margin=dict(l=20, r=20, t=50, b=30),
        legend=dict(orientation="h", yanchor="bottom", y=-0.38),
    )
    return fig


def build_mastery_figure_zyh(nodes: list[dict[str, Any]]) -> go.Figure:
    """绘制当前学科各状态知识点数量柱状图。"""
    order = ["mastered", "learning", "weak", "pending"]
    counts = {k: 0 for k in order}
    for n in nodes:
        st_key = n.get("status", "pending")
        counts[st_key] = counts.get(st_key, 0) + 1

    labels = [format_node_status_zyh(k) for k in order]
    values = [counts[k] for k in order]
    colors = ["#16a34a", "#2563eb", "#dc2626", "#94a3b8"]

    fig = go.Figure(
        data=[go.Bar(x=labels, y=values, marker_color=colors, text=values, textposition="auto")]
    )
    fig.update_layout(
        title="知识点掌握状态分布",
        xaxis_title="掌握状态",
        yaxis_title="知识点数量",
        height=370,
        margin=dict(l=20, r=20, t=50, b=30),
    )
    return fig


def build_quiz_trend_figure_zyh(quiz_history: list[dict[str, Any]]) -> go.Figure:
    """绘制近期测验正确率趋势折线图（按提交时间正序）。"""
    ordered = list(reversed(quiz_history[:12]))
    xs = [f"{idx + 1}. {str(r.get('node_name', ''))[:8]}" for idx, r in enumerate(ordered)]
    ys = [round(float(r.get("score_rate", 0)) * 100, 1) for r in ordered]
    fig = go.Figure(
        data=[
            go.Scatter(
                x=xs,
                y=ys,
                mode="lines+markers+text",
                text=[f"{int(v)}%" for v in ys],
                textposition="top center",
                line=dict(color="#2563eb", width=2.5),
            )
        ]
    )
    fig.add_hline(y=60, line_dash="dot", line_color="#dc2626", annotation_text="60% 补弱阈值")
    fig.update_layout(
        title="近期自测正确率变化趋势",
        xaxis_title="测验顺序与知识点",
        yaxis_title="正确率 (%)",
        yaxis_range=[0, 112],
        height=300,
        margin=dict(l=20, r=20, t=45, b=30),
    )
    return fig


def render_dashboard_page_zyh(
    subject: str,
    nodes: list[dict[str, Any]],
    tasks: list[dict[str, Any]],
    quiz_history: list[dict[str, Any]],
    db_connected: bool = False,
) -> None:
    """渲染学情总览看板主页面。"""
    st.subheader(f"学情总览看板 · {subject}")
    if db_connected:
        st.caption("已全链路接通真实 SQLite 数据库（M1 存储 + M2 采集推荐 + M3 遗忘曲线与动态重排）。")
    else:
        st.caption("当前使用离线模拟数据展示，连接 SQLite 数据库后将自动切换真实数据。")

    due_nodes = load_due_reviews_zyh(subject) if db_connected else []
    total = len(nodes)
    mastered_cnt = sum(1 for n in nodes if n.get("status") == "mastered")
    weak_cnt = sum(1 for n in nodes if n.get("status") == "weak")
    pending_tasks = sum(1 for t in tasks if not t.get("completed"))

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("知识点总数", f"{total} 个")
    c2.metric("已掌握", f"{mastered_cnt} 个", f"{int(mastered_cnt / total * 100) if total else 0}%")
    c3.metric("高危/到期复习", f"{len(due_nodes)} 个", delta=f"其中薄弱 {weak_cnt} 个", delta_color="inverse")
    c4.metric("待完成规划任务", f"{pending_tasks} 项", f"测验记录 {len(quiz_history)} 次")

    st.divider()
    col_left, col_right = st.columns([3, 2])
    with col_left:
        st.plotly_chart(build_retention_figure_zyh(nodes), use_container_width=True)
    with col_right:
        st.plotly_chart(build_mastery_figure_zyh(nodes), use_container_width=True)

    # M3 真实高危遗忘 / 到期预警
    if due_nodes:
        due_desc = "；".join(
            f"**{d.get('name', '')}**（当前保留率 `{d.get('current_retention', 0)}%`，状态 {format_node_status_zyh(d.get('status', ''))}）"
            for d in due_nodes[:4]
        )
        st.warning(f"M3 高危遗忘/到期复习预警：{due_desc} —— 动态规划器将优先保障其复习学时。")
    elif weak_cnt > 0:
        weak_names = "、".join(n.get("name", "") for n in nodes if n.get("status") == "weak")
        st.warning(f"薄弱节点提醒：**{weak_names}** 掌握度较低，建议前往「动态学习规划」触发补弱重排。")

    if quiz_history:
        st.plotly_chart(build_quiz_trend_figure_zyh(quiz_history), use_container_width=True)

    st.markdown("#### 学情驱动智能推荐（M2）")
    if nodes and db_connected:
        default_idx = next((i for i, n in enumerate(nodes) if n.get("status") == "weak"), 0)
        node_labels = [f"{n.get('name', '')}（{format_node_status_zyh(n.get('status', ''))}）" for n in nodes]
        chosen_label = st.selectbox(
            "选择知识点查看个性化推荐策略（切换薄弱 / 已掌握节点对比差异）",
            node_labels,
            index=default_idx,
            key=f"dash_rec_node_{subject}",
        )
        chosen_node = nodes[node_labels.index(chosen_label)]
        if isinstance(chosen_node.get("id"), int):
            rec_pack = load_recommended_resources_zyh(chosen_node["id"], top_k=4)
            strategy = rec_pack.get("strategy", "巩固提升推荐")
            rec_items = rec_pack.get("items") or []
            st.caption(f"当前推荐策略：**`{strategy}`**（基于节点「{chosen_node.get('name', '')}」当前学情动态加权排序）")
            if rec_items:
                rec_cols = st.columns(2)
                for idx, item in enumerate(rec_items):
                    with rec_cols[idx % 2]:
                        with st.container(border=True):
                            st.markdown(f"**{item.get('title', '')}**")
                            tags_str = " ".join(f"`{t}`" for t in (item.get("tags") or []))
                            st.caption(
                                f"来源: `{item.get('source', '')}` ｜ 难度: `{item.get('difficulty', '')}` ｜ "
                                f"质量分: **{item.get('quality_score', 0)}** ｜ {tags_str}"
                            )
                            st.write(item.get("description", ""))
                            if item.get("url"):
                                st.markdown(f"链接：`{item['url']}`")
            else:
                st.info("该学科暂无可推荐资源，可前往「多源资源库」检索 GitHub 或导入资料。")
    else:
        st.info("连接真实数据库后将在此展示基于节点掌握度的智能推荐资源。")

    st.markdown("#### 知识点前置图谱与 SM-2 参数明细")
    if nodes:
        rows = []
        for n in nodes:
            prereq = "、".join(n.get("prerequisites") or []) or "无（起始节点）"
            rows.append(
                {
                    "知识点": n.get("name", ""),
                    "前置依赖": prereq,
                    "状态": format_node_status_zyh(n.get("status", "")),
                    "难度": f"{n.get('difficulty', 1)}/5",
                    "熟练度(EF)": n.get("ef", 2.5),
                    "间隔(天)": n.get("interval_days", 1),
                    "上次正确率": f"{int(float(n.get('last_score', 0)) * 100)}%",
                    "下次复习日": n.get("next_review_date") or "-",
                }
            )
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.info("当前学科暂无知识点，请先生成或导入学习路线。")
