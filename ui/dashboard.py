# -*- coding: utf-8 -*-
"""
学情总览看板页面（赵殷昊维护）。
LN4 赛车遥测风暗黑看板：4 宫格真实 KPI 卡、按上次复习日对齐今日(D+0)保留率的 Apache ECharts 曲线与环形图、
内嵌 10 天微缩衰减曲线与进度条的数据表，以及 M2 学情驱动智能推荐。
所有自定义函数严格以 _zyh 结尾。
"""

from typing import Any
import pandas as pd
import streamlit as st

from services.data_bridge import (
    QUIZ_WEAK_THRESHOLD,
    RETENTION_ALERT_THRESHOLD,
    load_due_reviews_zyh,
    load_recommended_resources_zyh,
    load_retention_curve_zyh,
)
from ui.styles import (
    format_node_status_zyh,
    format_source_badge_md_zyh,
    render_page_header_zyh,
    sanitize_badge_text_zyh,
    sanitize_resource_desc_zyh,
)


def build_retention_figure_zyh(nodes: list[dict[str, Any]]) -> dict[str, Any]:
    """构建按距上次复习天数对齐今日(D+0)的未来 14 天 SM-2 记忆保留率预测曲线（Apache ECharts）。"""
    active_nodes = [n for n in nodes if n.get("status") != "pending"]
    if not active_nodes:
        active_nodes = nodes[:2]

    days = [f"D+{d}" for d in range(15)]
    table_data: dict[str, list[Any]] = {"day": days}
    series: list[dict[str, Any]] = []
    status_colors = {
        "mastered": "#00F0B5",
        "learning": "#D2FF00",
        "weak": "#FF3B5C",
        "pending": "#8F9389",
    }

    for idx, node in enumerate(active_nodes[:5]):
        try:
            ef = float(node.get("ef", 2.5))
            interval = int(node.get("interval_days", 1))
            status = str(node.get("status", "learning"))
            last_rev = str(node.get("last_reviewed_at") or "")
            curve = load_retention_curve_zyh(
                ef=ef,
                interval_days=interval,
                days_ahead=14,
                last_reviewed_at=last_rev,
            )
            col_name = f"{node.get('name', f'节点{idx + 1}')}（{format_node_status_zyh(status)}）"
            table_data[col_name] = [pt["retention"] for pt in curve]
            color = status_colors.get(status, "#D2FF00")

            series_cfg: dict[str, Any] = {
                "name": col_name,
                "type": "line",
                "smooth": True,
                "symbolSize": 6,
                "encode": {"x": "day", "y": col_name},
                "lineStyle": {
                    "width": 2.8,
                    "color": color,
                    "type": "dashed" if status == "weak" else "solid",
                    "shadowBlur": 10,
                    "shadowColor": "rgba(210, 255, 0, 0.28)" if color == "#D2FF00" else "rgba(0, 0, 0, 0.35)",
                },
                "itemStyle": {"color": color},
                "areaStyle": {"opacity": 0.08},
            }
            if idx == 0:
                series_cfg["markLine"] = {
                    "silent": True,
                    "symbol": "none",
                    "lineStyle": {"color": "#FF3B5C", "type": "dashed", "width": 1.5},
                    "label": {
                        "formatter": f"{RETENTION_ALERT_THRESHOLD}% 警戒线",
                        "position": "insideEndTop",
                        "color": "#FF3B5C",
                    },
                    "data": [{"yAxis": RETENTION_ALERT_THRESHOLD}],
                }
            series.append(series_cfg)
        except (TypeError, ValueError):
            continue

    df = pd.DataFrame(table_data)
    return {
        "backgroundColor": "transparent",
        "tooltip": {"trigger": "axis"},
        "legend": {"bottom": 0, "type": "scroll", "textStyle": {"color": "#C5C8BF"}},
        "grid": {"left": 46, "right": 24, "top": 24, "bottom": 48},
        "dataset": {"source": df},
        "xAxis": {
            "type": "category",
            "boundaryGap": False,
            "axisLine": {"lineStyle": {"color": "#2E302B"}},
            "axisLabel": {"color": "#989B92"},
        },
        "yAxis": {
            "type": "value",
            "min": 0,
            "max": 100,
            "name": "保留率(%)",
            "nameTextStyle": {"color": "#989B92"},
            "axisLabel": {"color": "#989B92"},
            "splitLine": {"lineStyle": {"color": "#232520", "type": "dashed"}},
        },
        "series": series,
    }


def build_mastery_figure_zyh(nodes: list[dict[str, Any]]) -> dict[str, Any]:
    """构建霓虹高对比度掌握状态环形分布图（Apache ECharts Donut）。"""
    order = [
        ("mastered", "已掌握", "#00F0B5"),
        ("learning", "学习中", "#D2FF00"),
        ("weak", "薄弱待补", "#FF3B5C"),
        ("pending", "未开始", "#4B4E47"),
    ]
    counts = {k: 0 for k, _, _ in order}
    for n in nodes:
        st_key = n.get("status", "pending")
        counts[st_key] = counts.get(st_key, 0) + 1

    pie_data = [
        {"name": label, "value": counts[key], "itemStyle": {"color": color}}
        for key, label, color in order
        if counts[key] > 0
    ]
    if not pie_data:
        pie_data = [{"name": "暂无数据", "value": 1, "itemStyle": {"color": "#2E302B"}}]

    return {
        "backgroundColor": "transparent",
        "tooltip": {"trigger": "item", "formatter": "{b}: {c} 个 ({d}%)"},
        "legend": {"bottom": 0, "icon": "rect", "textStyle": {"color": "#C5C8BF"}},
        "series": [
            {
                "name": "掌握状态",
                "type": "pie",
                "radius": ["52%", "76%"],
                "center": ["50%", "44%"],
                "avoidLabelOverlap": True,
                "itemStyle": {"borderRadius": 4, "borderColor": "#141513", "borderWidth": 3},
                "label": {"show": True, "formatter": "{b}\n{c}个", "color": "#E5E7DF"},
                "data": pie_data,
            }
        ],
    }


def build_quiz_trend_figure_zyh(quiz_history: list[dict[str, Any]]) -> dict[str, Any]:
    """构建荧光青柠色系自测正确率遥测面积趋势图（Apache ECharts）。"""
    ordered = list(reversed(quiz_history[:12]))
    weak_pct = int(QUIZ_WEAK_THRESHOLD * 100)
    df = pd.DataFrame(
        {
            "attempt": [f"#{idx + 1} {str(r.get('node_name', ''))[:6]}" for idx, r in enumerate(ordered)],
            "正确率": [round(float(r.get("score_rate", 0)) * 100, 1) for r in ordered],
        }
    )
    return {
        "backgroundColor": "transparent",
        "tooltip": {"trigger": "axis"},
        "grid": {"left": 46, "right": 24, "top": 24, "bottom": 36},
        "dataset": {"source": df},
        "xAxis": {
            "type": "category",
            "boundaryGap": False,
            "axisLine": {"lineStyle": {"color": "#2E302B"}},
            "axisLabel": {"color": "#989B92"},
        },
        "yAxis": {
            "type": "value",
            "min": 0,
            "max": 100,
            "name": "正确率(%)",
            "nameTextStyle": {"color": "#989B92"},
            "axisLabel": {"color": "#989B92"},
            "splitLine": {"lineStyle": {"color": "#232520", "type": "dashed"}},
        },
        "series": [
            {
                "name": "正确率",
                "type": "line",
                "smooth": True,
                "symbolSize": 7,
                "encode": {"x": "attempt", "y": "正确率"},
                "lineStyle": {
                    "width": 2.8,
                    "color": "#D2FF00",
                    "shadowBlur": 12,
                    "shadowColor": "rgba(210, 255, 0, 0.35)",
                },
                "itemStyle": {"color": "#D2FF00"},
                "areaStyle": {"color": "#D2FF00", "opacity": 0.12},
                "markLine": {
                    "silent": True,
                    "symbol": "none",
                    "lineStyle": {"color": "#FF3B5C", "type": "dotted", "width": 1.5},
                    "label": {"formatter": f"{weak_pct}% 补弱阈值", "position": "insideEndTop", "color": "#FF3B5C"},
                    "data": [{"yAxis": weak_pct}],
                },
            }
        ],
    }


def render_dashboard_page_zyh(
    subject: str,
    nodes: list[dict[str, Any]],
    tasks: list[dict[str, Any]],
    quiz_history: list[dict[str, Any]],
    db_connected: bool = False,
) -> None:
    """渲染 LN4 暗黑高能风格学情总览看板页面。"""
    badges = (
        [
            ("SQLITE LIVE", ":material/database:", "green"),
            ("SM-2 ENGINE", ":material/show_chart:", "blue"),
            ("M2 RECOMMENDER", ":material/auto_awesome:", "violet"),
        ]
        if db_connected
        else [("OFFLINE MOCK", ":material/cloud_off:", "orange")]
    )
    render_page_header_zyh(
        title=f"学情总览看板 · {subject}",
        subtitle="实时遥测工科知识前置依赖、SM-2 记忆衰减轨迹与动态复习负荷",
        icon=":material/dashboard:",
        badges=badges,
    )

    due_nodes = load_due_reviews_zyh(subject) if db_connected else []
    total = len(nodes)
    mastered_cnt = sum(1 for n in nodes if n.get("status") == "mastered")
    weak_cnt = sum(1 for n in nodes if n.get("status") == "weak")
    done_tasks = sum(1 for t in tasks if t.get("completed"))
    pending_tasks = len(tasks) - done_tasks

    # 严格按近 10 次测验计算均值，与标签表述完全一致
    recent_quizzes = quiz_history[:10]
    avg_score = (
        int(round(sum(float(q.get("score_rate", 0)) for q in recent_quizzes) / len(recent_quizzes) * 100))
        if recent_quizzes
        else 0
    )

    mastery_spark = [int(float(n.get("last_score", 0)) * 100) for n in nodes] if len(nodes) >= 2 else None
    due_spark = [float(d.get("current_retention", 0)) for d in due_nodes] if len(due_nodes) >= 2 else None
    task_spark = [float(t.get("allocated_hours", 1.0)) for t in tasks[:10]] if len(tasks) >= 2 else None
    quiz_spark = (
        [int(float(q.get("score_rate", 0)) * 100) for q in reversed(recent_quizzes)]
        if len(recent_quizzes) >= 2
        else None
    )

    with st.grid(4, gap="medium"):
        st.metric(
            "知识掌握进度",
            f"{int(mastered_cnt / total * 100) if total else 0}%",
            delta=f"{mastered_cnt}/{total} 已掌握",
            icon=":material/verified:",
            border=True,
            height="stretch",
            chart_data=mastery_spark,
            chart_type="bar",
        )
        st.metric(
            "高危 / 到期复习",
            f"{len(due_nodes)} 个",
            delta=f"薄弱 {weak_cnt} 个" if weak_cnt else "状态稳定",
            delta_color="inverse" if weak_cnt else "normal",
            icon=":material/notifications_active:",
            border=True,
            height="stretch",
            chart_data=due_spark,
            chart_type="line",
        )
        st.metric(
            "待执行日程任务",
            f"{pending_tasks} 项",
            delta=f"已完成 {done_tasks} 项",
            icon=":material/task_alt:",
            border=True,
            height="stretch",
            chart_data=task_spark,
            chart_type="bar",
        )
        st.metric(
            "近 10 次平均正确率",
            f"{avg_score}%" if recent_quizzes else "暂无",
            delta=f"近 {len(recent_quizzes)} 次 / 共 {len(quiz_history)} 次",
            icon=":material/insights:",
            border=True,
            height="stretch",
            chart_data=quiz_spark,
            chart_type="area",
        )

    if due_nodes:
        due_desc = " ｜ ".join(
            f"**{d.get('name', '')}**（今日保留率 {d.get('current_retention', 0)}%）"
            for d in due_nodes[:4]
        )
        st.warning(
            f"{due_desc} —— 动态规划器将自动优先保障这些节点的复习学时。",
            title="高危遗忘 / 到期复习提醒",
            icon=":material/warning:",
        )

    st.space("small")
    col_left, col_right = st.columns([3, 2], gap="medium")
    with col_left:
        with st.container(border=True):
            st.markdown("##### :material/show_chart: 未来 14 天记忆保留率遥测曲线（SM-2）")
            st.caption(
                f"今日(D+0)已按距上次复习天数折算当前保留率，与上方预警完全一致；低于 {RETENTION_ALERT_THRESHOLD}% 警戒线自动优先复习"
            )
            st.echarts_chart(
                build_retention_figure_zyh(nodes),
                height=340,
                alt=f"{subject}知识点未来14天SM-2记忆保留率预测曲线",
            )
    with col_right:
        with st.container(border=True):
            st.markdown("##### :material/donut_large: 知识点掌握状态分布")
            st.caption(f"当前学科共 {total} 个核心节点，按前置依赖顺序组织")
            st.echarts_chart(
                build_mastery_figure_zyh(nodes),
                height=340,
                alt=f"{subject}知识点掌握状态环形分布图",
            )

    if quiz_history:
        with st.container(border=True):
            st.markdown("##### :material/trending_up: 近期自测正确率遥测趋势")
            st.caption(f"低于 {int(QUIZ_WEAK_THRESHOLD * 100)}% 阈值将触发间隔重置与次日卡壳补弱重排")
            st.echarts_chart(
                build_quiz_trend_figure_zyh(quiz_history),
                height=260,
                alt=f"{subject}近期自测正确率变化趋势图",
            )

    with st.container(border=True):
        st.markdown("##### :material/auto_awesome: 学情驱动智能资源推荐（M2）")
        if nodes and db_connected:
            default_idx = next((i for i, n in enumerate(nodes) if n.get("status") == "weak"), 0)
            node_labels = [
                f"{n.get('name', '')}（{format_node_status_zyh(n.get('status', ''))}）"
                for n in nodes
            ]
            sel_col, badge_col = st.columns([3, 2], vertical_alignment="bottom")
            with sel_col:
                chosen_label = st.selectbox(
                    "选择知识点查看个性化推荐策略（切换薄弱与已掌握节点对比）",
                    node_labels,
                    index=default_idx,
                    key=f"dash_rec_node_{subject}",
                )
            chosen_node = nodes[node_labels.index(chosen_label)]
            rec_pack = (
                load_recommended_resources_zyh(chosen_node["id"], top_k=4)
                if isinstance(chosen_node.get("id"), int)
                else {"strategy": "巩固提升推荐", "items": []}
            )
            strategy = rec_pack.get("strategy", "巩固提升推荐")
            s_color = "red" if "补弱" in strategy else ("green" if "进阶" in strategy else "blue")
            with badge_col:
                with st.container(horizontal=True, horizontal_alignment="right"):
                    st.badge(strategy, icon=":material/recommend:", color=s_color)

            rec_items = rec_pack.get("items") or []
            if rec_items:
                rec_cols = st.columns(2, gap="medium")
                for idx, item in enumerate(rec_items):
                    with rec_cols[idx % 2]:
                        with st.container(border=True):
                            st.markdown(f"**{item.get('title', '')}**")
                            tags_md = " ".join(
                                f":gray-badge[{sanitize_badge_text_zyh(t)}]"
                                for t in (item.get("tags") or [])[:3]
                            )
                            st.markdown(
                                f"{format_source_badge_md_zyh(item.get('source', ''))} "
                                f":yellow-badge[质量分 {item.get('quality_score', 0)}] {tags_md}"
                            )
                            st.caption(sanitize_resource_desc_zyh(str(item.get("description", "")), max_len=120))
                            url = str(item.get("url", ""))
                            if url.startswith(("http://", "https://")):
                                st.link_button(
                                    "访问学习资源",
                                    url,
                                    icon=":material/open_in_new:",
                                    width="content",
                                )
            else:
                st.caption("该学科暂无可推荐资源，可前往「多源资源库」检索 GitHub 后点击「归入当前学科」。")
        else:
            st.caption("连接真实数据库后将在此展示基于节点掌握度的个性化推荐资源。")

    with st.container(border=True):
        st.markdown("##### :material/account_tree: 知识点前置图谱与 SM-2 参数明细")
        if nodes:
            rows = []
            for n in nodes:
                prereq = "、".join(n.get("prerequisites") or []) or "起始节点"
                ef_val = float(n.get("ef", 2.5))
                iv_val = int(n.get("interval_days", 1))
                last_rev = str(n.get("last_reviewed_at") or "")
                mini_curve = [
                    pt["retention"]
                    for pt in load_retention_curve_zyh(
                        ef_val, iv_val, days_ahead=10, last_reviewed_at=last_rev
                    )
                ]
                rows.append(
                    {
                        "知识点": n.get("name", ""),
                        "前置依赖": prereq,
                        "状态": [format_node_status_zyh(n.get("status", ""))],
                        "今日保留率": mini_curve[0] if mini_curve else 100.0,
                        "掌握正确率": int(round(float(n.get("last_score", 0)) * 100)),
                        "10天衰减预览": mini_curve,
                        "熟练度(EF)": round(ef_val, 2),
                        "间隔(天)": iv_val,
                        "下次复习日": n.get("next_review_date") or "-",
                    }
                )
            st.dataframe(
                pd.DataFrame(rows),
                hide_index=True,
                alt=f"{subject}知识点前置依赖与SM-2参数明细表",
                column_config={
                    "状态": st.column_config.MultiselectColumn(
                        "状态",
                        options=["已掌握", "学习中", "薄弱待补", "未开始"],
                        color=["#00F0B5", "#D2FF00", "#FF3B5C", "#8F9389"],
                    ),
                    "今日保留率": st.column_config.NumberColumn("今日保留率", format="%.1f%%"),
                    "掌握正确率": st.column_config.ProgressColumn(
                        "上次正确率",
                        min_value=0,
                        max_value=100,
                        format="%d%%",
                    ),
                    "10天衰减预览": st.column_config.LineChartColumn(
                        "未来10天衰减",
                        y_min=0,
                        y_max=100,
                    ),
                    "熟练度(EF)": st.column_config.NumberColumn("EF", format="%.2f"),
                },
            )
        else:
            st.caption("当前学科暂无知识点，请前往「动态学习规划」生成学习路线。")
