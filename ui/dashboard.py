# -*- coding: utf-8 -*-
"""
学情总览看板页面（赵殷昊维护）。
采用现代学术工作台清爽布局（浅/深双模自动适配）：
1. 首屏核心区：4 宫格无误导 KPI + 「今日优先建议」一键行动台；
2. 双核心图表：未来 14 天 SM-2 记忆保留率曲线 + 掌握状态分布环形图；
3. 局部切换工作区（@st.fragment）：在「知识图谱与复习参数（DAG+9列表）/ 个性化资源推荐 / 自测成绩走势」间秒切，告别冗长滚动。
所有自定义函数严格以 _zyh 结尾。
"""

from typing import Any
import pandas as pd
import streamlit as st

from services.data_bridge import (
    QUIZ_WEAK_THRESHOLD,
    RETENTION_ALERT_THRESHOLD,
    load_critical_path_zyh,
    load_due_reviews_zyh,
    load_global_due_reviews_zyh,
    load_global_study_stats_zyh,
    load_recommended_resources_zyh,
    load_retention_curve_zyh,
    load_review_forecast_zyh,
)
from ui.styles import (
    format_node_status_zyh,
    format_source_badge_md_zyh,
    format_tag_cn_zyh,
    get_active_theme_zyh,
    render_page_header_zyh,
    sanitize_resource_desc_zyh,
)


def get_chart_palette_zyh() -> dict[str, Any]:
    """根据当前选中的界面色调返回统一的学术图表调色板与坐标轴颜色。"""
    t = get_active_theme_zyh()
    accent = t["accent"]
    return {
        "text": "#0F172A",
        "muted": "#64748B",
        "axis": "#CBD5E1",
        "grid": "#E2E8F0",
        "pie_border": "#FFFFFF",
        "primary": accent,
        "mastered": "#059669",
        "learning": accent,
        "weak": "#DC2626",
        "pending": "#CBD5E1",
        "lines": list(t["chart_lines"]),
        "dag": {
            "mastered": ("#ECFDF5", "#065F46", "#10B981"),
            "learning": t["dag_learning"],
            "weak": ("#FEF2F2", "#B91C1C", "#EF4444"),
            "pending": ("#F8FAFC", "#475569", "#CBD5E1"),
        },
        "edge": "#94A3B8",
    }


def build_retention_figure_zyh(nodes: list[dict[str, Any]]) -> dict[str, Any]:
    """构建按距上次复习天数对齐今日(D+0)的未来 14 天 SM-2 记忆保留率预测曲线（双模适配）。"""
    pal = get_chart_palette_zyh()
    active_nodes = [n for n in nodes if n.get("status") != "pending" and n.get("last_reviewed_at")]
    if not active_nodes:
        active_nodes = nodes[:2]

    days = [f"D+{d}" for d in range(15)]
    table_data: dict[str, list[Any]] = {"day": days}
    series: list[dict[str, Any]] = []
    line_palette = pal["lines"]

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
            color = line_palette[idx % len(line_palette)]

            series_cfg: dict[str, Any] = {
                "name": col_name,
                "type": "line",
                "smooth": 0.35,
                "showSymbol": False,
                "symbol": "circle",
                "symbolSize": 7,
                "encode": {"x": "day", "y": col_name},
                "lineStyle": {
                    "width": 2.6,
                    "color": color,
                    "type": "dashed" if status == "weak" else "solid",
                },
                "itemStyle": {"color": color, "borderColor": "#FFFFFF", "borderWidth": 2},
                "emphasis": {"focus": "series", "scale": 1.3},
                "areaStyle": {
                    "color": {
                        "type": "linear",
                        "x": 0,
                        "y": 0,
                        "x2": 0,
                        "y2": 1,
                        "colorStops": [
                            {"offset": 0, "color": f"{color}26"},
                            {"offset": 1, "color": f"{color}02"},
                        ],
                    }
                },
            }
            if idx == 0:
                series_cfg["markLine"] = {
                    "silent": True,
                    "symbol": "none",
                    "lineStyle": {"color": pal["weak"], "type": "dashed", "width": 1.4},
                    "label": {
                        "formatter": f"{RETENTION_ALERT_THRESHOLD}% 复习警戒线",
                        "position": "insideEndTop",
                        "color": pal["weak"],
                        "fontWeight": 600,
                        "fontSize": 11,
                    },
                    "data": [{"yAxis": RETENTION_ALERT_THRESHOLD}],
                }
                series_cfg["markArea"] = {
                    "silent": True,
                    "itemStyle": {"color": "rgba(220, 38, 38, 0.035)"},
                    "data": [[{"yAxis": 0}, {"yAxis": RETENTION_ALERT_THRESHOLD}]],
                }
            series.append(series_cfg)
        except (TypeError, ValueError):
            continue

    df = pd.DataFrame(table_data)
    return {
        "backgroundColor": "transparent",
        "tooltip": {
            "trigger": "axis",
            "backgroundColor": "rgba(255, 255, 255, 0.96)",
            "borderColor": "#E2E8F0",
            "borderWidth": 1,
            "textStyle": {"color": pal["text"], "fontSize": 12},
        },
        "legend": {
            "bottom": 0,
            "type": "scroll",
            "icon": "roundRect",
            "itemWidth": 12,
            "itemHeight": 6,
            "textStyle": {"color": pal["muted"], "fontSize": 12},
        },
        "grid": {"left": 46, "right": 20, "top": 24, "bottom": 44},
        "dataset": {"source": df},
        "xAxis": {
            "type": "category",
            "boundaryGap": False,
            "axisLine": {"lineStyle": {"color": pal["axis"]}},
            "axisTick": {"show": False},
            "axisLabel": {"color": pal["muted"], "fontSize": 11},
        },
        "yAxis": {
            "type": "value",
            "min": 0,
            "max": 100,
            "name": "保留率(%)",
            "nameTextStyle": {"color": pal["muted"], "fontSize": 11},
            "axisLabel": {"color": pal["muted"], "fontSize": 11},
            "splitLine": {"lineStyle": {"color": pal["grid"], "type": "dashed"}},
        },
        "series": series,
    }


def build_mastery_figure_zyh(nodes: list[dict[str, Any]]) -> dict[str, Any]:
    """构建带中心掌握率读数与圆角分段的知识点掌握状态环形图（Apache ECharts）。"""
    pal = get_chart_palette_zyh()
    order = [
        ("mastered", "已掌握", pal["mastered"]),
        ("learning", "学习中", pal["learning"]),
        ("weak", "薄弱待补", pal["weak"]),
        ("pending", "未开始", pal["pending"]),
    ]
    counts = {k: 0 for k, _, _ in order}
    for n in nodes:
        st_key = n.get("status", "pending")
        counts[st_key] = counts.get(st_key, 0) + 1

    total = len(nodes)
    mastered = counts["mastered"]
    pct = int(round(mastered / total * 100)) if total else 0

    pie_data = [
        {"name": label, "value": counts[key], "itemStyle": {"color": color}}
        for key, label, color in order
        if counts[key] > 0
    ]
    if not pie_data:
        pie_data = [{"name": "暂无数据", "value": 1, "itemStyle": {"color": pal["grid"]}}]

    return {
        "backgroundColor": "transparent",
        "title": {
            "text": f"{pct}%",
            "subtext": f"已掌握 {mastered}/{total}",
            "left": "center",
            "top": "36%",
            "itemGap": 4,
            "textStyle": {"fontSize": 24, "fontWeight": 800, "color": pal["text"]},
            "subtextStyle": {"fontSize": 12, "color": pal["muted"]},
        },
        "tooltip": {
            "trigger": "item",
            "formatter": "{b}: {c} 个 ({d}%)",
            "backgroundColor": "rgba(255, 255, 255, 0.96)",
            "borderColor": "#E2E8F0",
            "borderWidth": 1,
            "textStyle": {"color": pal["text"], "fontSize": 12},
        },
        "legend": {
            "bottom": 0,
            "icon": "circle",
            "itemWidth": 9,
            "itemHeight": 9,
            "textStyle": {"color": pal["muted"], "fontSize": 12},
        },
        "series": [
            {
                "name": "掌握状态",
                "type": "pie",
                "radius": ["52%", "70%"],
                "center": ["50%", "44%"],
                "padAngle": 3,
                "avoidLabelOverlap": True,
                "itemStyle": {"borderRadius": 8, "borderColor": pal["pie_border"], "borderWidth": 2},
                "label": {
                    "show": True,
                    "formatter": "{b}\n{c}个",
                    "color": pal["text"],
                    "fontSize": 11,
                },
                "labelLine": {"length": 8, "length2": 8, "smooth": True},
                "emphasis": {"scale": True, "scaleSize": 5},
                "data": pie_data,
            }
        ],
    }


def build_dag_figure_zyh(nodes: list[dict[str, Any]]) -> dict[str, Any]:
    """构建按拓扑层级排布的知识点前置依赖有向图（Apache ECharts Graph），双模柔和配色。"""
    if not nodes:
        return {"backgroundColor": "transparent", "series": []}

    pal = get_chart_palette_zyh()
    by_name = {str(n.get("name", "")): n for n in nodes if n.get("name")}
    depth_map: dict[str, int] = {name: 0 for name in by_name}
    for _ in range(len(by_name)):
        changed = False
        for name, node in by_name.items():
            prereqs = [p for p in (node.get("prerequisites") or []) if p in by_name and p != name]
            if prereqs:
                new_d = max(depth_map[p] for p in prereqs) + 1
                if new_d > depth_map[name]:
                    depth_map[name] = new_d
                    changed = True
        if not changed:
            break

    layers: dict[int, list[str]] = {}
    for name, d in depth_map.items():
        layers.setdefault(d, []).append(name)

    style_map = pal["dag"]
    graph_nodes: list[dict[str, Any]] = []
    graph_links: list[dict[str, Any]] = []
    max_depth = max(layers.keys(), default=0)
    x_step = 180 if max_depth <= 6 else 145

    for depth, names in sorted(layers.items()):
        count_in_layer = len(names)
        for row_idx, name in enumerate(names):
            node = by_name[name]
            status = str(node.get("status", "pending"))
            bg, fg, border = style_map.get(status, style_map["pending"])
            y_pos = (row_idx - (count_in_layer - 1) / 2.0) * 115
            if count_in_layer == 1 and max_depth >= 4:
                y_pos = -24 if depth % 2 == 0 else 24
            status_cn = format_node_status_zyh(status)
            diff_stars = "★" * int(node.get("difficulty", 1) or 1)
            next_rev = node.get("next_review_date") or "未开始"
            tip = (
                f"<b>{name}</b><br/>"
                f"状态：{status_cn}<br/>"
                f"预计学时：{node.get('estimated_hours', 1.0)}h ｜ 难度：{diff_stars}<br/>"
                f"熟练度 EF：{round(float(node.get('ef', 2.5)), 2)} ｜ 下次复习：{next_rev}"
            )
            graph_nodes.append(
                {
                    "name": name,
                    "x": depth * x_step,
                    "y": y_pos,
                    "symbol": "roundRect",
                    "symbolSize": [max(92, min(138, len(name) * 15 + 26)), 42],
                    "itemStyle": {
                        "color": bg,
                        "borderColor": border,
                        "borderWidth": 2,
                        "shadowBlur": 10,
                        "shadowOffsetY": 3,
                        "shadowColor": "rgba(15, 23, 42, 0.08)",
                    },
                    "label": {
                        "show": True,
                        "color": fg,
                        "fontWeight": 600,
                        "fontSize": 12,
                    },
                    "tooltip": {"formatter": tip},
                }
            )
            for pre in node.get("prerequisites") or []:
                if pre in by_name and pre != name:
                    graph_links.append(
                        {
                            "source": pre,
                            "target": name,
                            "lineStyle": {"color": pal["edge"], "width": 2, "curveness": 0.12},
                        }
                    )

    return {
        "backgroundColor": "transparent",
        "tooltip": {
            "trigger": "item",
            "backgroundColor": "rgba(255, 255, 255, 0.96)",
            "borderColor": "#E2E8F0",
            "borderWidth": 1,
            "textStyle": {"color": pal["text"], "fontSize": 12},
        },
        "series": [
            {
                "type": "graph",
                "layout": "none",
                "roam": True,
                "selectedMode": "single",
                "edgeSymbol": ["none", "arrow"],
                "edgeSymbolSize": [4, 10],
                "data": graph_nodes,
                "links": graph_links,
                "select": {
                    "itemStyle": {
                        "borderColor": pal["primary"],
                        "borderWidth": 3,
                        "shadowBlur": 16,
                        "shadowColor": f"{pal['primary']}44",
                    }
                },
                "emphasis": {
                    "focus": "adjacency",
                    "lineStyle": {"color": pal["primary"], "width": 3},
                },
            }
        ],
    }


def extract_selected_dag_node_zyh(
    event: Any, dag_opt: dict[str, Any], nodes: list[dict[str, Any]]
) -> dict[str, Any] | None:
    """解析 ECharts DAG 点击选中事件，返回被点中节点的完整字典。"""
    if event is None:
        return None
    sel = getattr(event, "selection", None)
    if sel is None:
        return None
    groups = sel.get("selected") if isinstance(sel, dict) else getattr(sel, "selected", None)
    if not groups:
        return None
    graph_data = ((dag_opt.get("series") or [{}])[0]).get("data") or []
    by_name = {str(n.get("name", "")): n for n in nodes if n.get("name")}
    for grp in groups:
        if isinstance(grp, dict):
            dtype = grp.get("data_type")
            indices = grp.get("data_indices") or []
        else:
            dtype = getattr(grp, "data_type", None)
            indices = getattr(grp, "data_indices", None) or []
        if dtype and dtype != "node":
            continue
        for idx in indices:
            if isinstance(idx, int) and 0 <= idx < len(graph_data):
                nm = str(graph_data[idx].get("name", ""))
                if nm in by_name:
                    return by_name[nm]
    return None


def build_quiz_trend_figure_zyh(quiz_history: list[dict[str, Any]]) -> dict[str, Any]:
    """构建双模自适应自测正确率变化趋势图（Apache ECharts）。"""
    pal = get_chart_palette_zyh()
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
            "axisLine": {"lineStyle": {"color": pal["axis"]}},
            "axisLabel": {"color": pal["muted"]},
        },
        "yAxis": {
            "type": "value",
            "min": 0,
            "max": 100,
            "name": "正确率(%)",
            "nameTextStyle": {"color": pal["muted"]},
            "axisLabel": {"color": pal["muted"]},
            "splitLine": {"lineStyle": {"color": pal["grid"], "type": "dashed"}},
        },
        "series": [
            {
                "name": "正确率",
                "type": "line",
                "smooth": 0.35,
                "symbol": "circle",
                "symbolSize": 8,
                "encode": {"x": "attempt", "y": "正确率"},
                "lineStyle": {"width": 2.8, "color": pal["primary"]},
                "itemStyle": {"color": pal["primary"], "borderColor": "#FFFFFF", "borderWidth": 2},
                "areaStyle": {
                    "color": {
                        "type": "linear",
                        "x": 0,
                        "y": 0,
                        "x2": 0,
                        "y2": 1,
                        "colorStops": [
                            {"offset": 0, "color": f"{pal['primary']}30"},
                            {"offset": 1, "color": f"{pal['primary']}02"},
                        ],
                    }
                },
                "markLine": {
                    "silent": True,
                    "symbol": "none",
                    "lineStyle": {"color": pal["weak"], "type": "dotted", "width": 1.5},
                    "label": {"formatter": f"{weak_pct}% 补弱阈值", "position": "insideEndTop", "color": pal["weak"]},
                    "data": [{"yAxis": weak_pct}],
                },
            }
        ],
    }


def build_subject_comparison_figure_zyh(global_stats: dict[str, Any]) -> dict[str, Any]:
    """构建跨全部学科的掌握率、知识覆盖率与平均自测正确率分组对比柱状图（Apache ECharts）。"""
    pal = get_chart_palette_zyh()
    per_subj = global_stats.get("per_subject") or []
    df = pd.DataFrame(
        {
            "学科": [str(r.get("subject", "")) for r in per_subj] or ["暂无"],
            "掌握率": [float(r.get("mastery_pct", 0.0)) for r in per_subj] or [0.0],
            "平均正确率": [float(r.get("avg_quiz_pct", 0.0)) for r in per_subj] or [0.0],
            "已学覆盖率": [float(r.get("coverage_pct", 0.0)) for r in per_subj] or [0.0],
        }
    )
    return {
        "backgroundColor": "transparent",
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
        "legend": {
            "bottom": 0,
            "icon": "roundRect",
            "itemWidth": 11,
            "itemHeight": 7,
            "textStyle": {"color": pal["muted"], "fontSize": 12},
        },
        "grid": {"left": 44, "right": 18, "top": 22, "bottom": 42},
        "dataset": {"source": df},
        "xAxis": {
            "type": "category",
            "axisLine": {"lineStyle": {"color": pal["axis"]}},
            "axisLabel": {"color": pal["muted"], "fontSize": 11},
        },
        "yAxis": {
            "type": "value",
            "min": 0,
            "max": 100,
            "name": "比例(%)",
            "nameTextStyle": {"color": pal["muted"], "fontSize": 11},
            "axisLabel": {"color": pal["muted"], "fontSize": 11},
            "splitLine": {"lineStyle": {"color": pal["grid"], "type": "dashed"}},
        },
        "series": [
            {
                "name": "掌握率",
                "type": "bar",
                "barMaxWidth": 22,
                "encode": {"x": "学科", "y": "掌握率"},
                "itemStyle": {"color": pal["mastered"], "borderRadius": [5, 5, 0, 0]},
            },
            {
                "name": "平均正确率",
                "type": "bar",
                "barMaxWidth": 22,
                "encode": {"x": "学科", "y": "平均正确率"},
                "itemStyle": {"color": pal["primary"], "borderRadius": [5, 5, 0, 0]},
            },
            {
                "name": "已学覆盖率",
                "type": "bar",
                "barMaxWidth": 22,
                "encode": {"x": "学科", "y": "已学覆盖率"},
                "itemStyle": {"color": "#94A3B8", "borderRadius": [5, 5, 0, 0]},
            },
        ],
    }


def build_daily_workload_figure_zyh(
    tasks: list[dict[str, Any]], daily_hours: float = 2.0
) -> dict[str, Any]:
    """构建按计划日期汇总的已完成/待完成每日学习学时堆叠柱状图（含每日预算红线）。"""
    pal = get_chart_palette_zyh()
    bucket: dict[str, dict[str, float]] = {}
    for t in tasks or []:
        d_str = str(t.get("plan_date", "")).strip()
        if not d_str:
            continue
        hrs = float(t.get("allocated_hours", 0.0) or 0.0)
        entry = bucket.setdefault(d_str, {"done": 0.0, "todo": 0.0})
        if t.get("completed"):
            entry["done"] = round(entry["done"] + hrs, 2)
        else:
            entry["todo"] = round(entry["todo"] + hrs, 2)

    sorted_days = sorted(bucket.keys())[:14]
    df = pd.DataFrame(
        {
            "日期": [d[5:] if len(d) >= 10 else d for d in sorted_days] or ["暂无"],
            "已完成学时": [bucket[d]["done"] for d in sorted_days] or [0.0],
            "待完成学时": [bucket[d]["todo"] for d in sorted_days] or [0.0],
        }
    )
    y_upper = max(
        float(daily_hours) + 0.5,
        max((bucket[d]["done"] + bucket[d]["todo"] for d in sorted_days), default=2.0) + 0.5,
    )
    return {
        "backgroundColor": "transparent",
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
        "legend": {
            "bottom": 0,
            "icon": "roundRect",
            "itemWidth": 11,
            "itemHeight": 7,
            "textStyle": {"color": pal["muted"], "fontSize": 12},
        },
        "grid": {"left": 44, "right": 18, "top": 24, "bottom": 42},
        "dataset": {"source": df},
        "xAxis": {
            "type": "category",
            "axisLine": {"lineStyle": {"color": pal["axis"]}},
            "axisLabel": {"color": pal["muted"], "fontSize": 11},
        },
        "yAxis": {
            "type": "value",
            "min": 0,
            "max": round(y_upper, 1),
            "name": "学时(h)",
            "nameTextStyle": {"color": pal["muted"], "fontSize": 11},
            "axisLabel": {"color": pal["muted"], "fontSize": 11},
            "splitLine": {"lineStyle": {"color": pal["grid"], "type": "dashed"}},
        },
        "series": [
            {
                "name": "已完成学时",
                "type": "bar",
                "stack": "hours",
                "barMaxWidth": 26,
                "encode": {"x": "日期", "y": "已完成学时"},
                "itemStyle": {"color": pal["mastered"], "borderRadius": [0, 0, 4, 4]},
            },
            {
                "name": "待完成学时",
                "type": "bar",
                "stack": "hours",
                "barMaxWidth": 26,
                "encode": {"x": "日期", "y": "待完成学时"},
                "itemStyle": {"color": pal["primary"], "borderRadius": [5, 5, 0, 0]},
                "markLine": {
                    "silent": True,
                    "symbol": "none",
                    "lineStyle": {"color": "#D97706", "type": "dashed", "width": 1.4},
                    "label": {
                        "formatter": f"每日预算 {daily_hours:g}h",
                        "position": "insideEndTop",
                        "color": "#B45309",
                        "fontSize": 11,
                    },
                    "data": [{"yAxis": float(daily_hours)}],
                },
            },
        ],
    }


def build_review_forecast_figure_zyh(forecast: list[dict[str, Any]]) -> dict[str, Any]:
    """构建未来 7 天全站/单科每日到期与高危遗忘复习积压预测柱状图（Apache ECharts）。"""
    pal = get_chart_palette_zyh()
    rows = forecast or []
    df = pd.DataFrame(
        {
            "日期": [str(r.get("date", ""))[5:] if len(str(r.get("date", ""))) >= 10 else str(r.get("date", "")) for r in rows] or ["暂无"],
            "待复习节点数": [int(r.get("due_count", 0) or 0) for r in rows] or [0],
        }
    )
    return {
        "backgroundColor": "transparent",
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
        "grid": {"left": 44, "right": 18, "top": 24, "bottom": 30},
        "dataset": {"source": df},
        "xAxis": {
            "type": "category",
            "axisLine": {"lineStyle": {"color": pal["axis"]}},
            "axisLabel": {"color": pal["muted"], "fontSize": 11},
        },
        "yAxis": {
            "type": "value",
            "minInterval": 1,
            "name": "积压数(个)",
            "nameTextStyle": {"color": pal["muted"], "fontSize": 11},
            "axisLabel": {"color": pal["muted"], "fontSize": 11},
            "splitLine": {"lineStyle": {"color": pal["grid"], "type": "dashed"}},
        },
        "series": [
            {
                "name": "待复习节点数",
                "type": "bar",
                "barMaxWidth": 28,
                "encode": {"x": "日期", "y": "待复习节点数"},
                "itemStyle": {
                    "borderRadius": [6, 6, 0, 0],
                    "color": {
                        "type": "linear",
                        "x": 0,
                        "y": 0,
                        "x2": 0,
                        "y2": 1,
                        "colorStops": [
                            {"offset": 0, "color": "#EA580C"},
                            {"offset": 1, "color": "#FDBA74"},
                        ],
                    },
                },
            }
        ],
    }


def render_dashboard_recs_panel_zyh(
    subject: str, nodes: list[dict[str, Any]], db_connected: bool
) -> None:
    """渲染个性化学习资源推荐卡片面板（2x2 等高布局）。"""
    with st.container(border=True):
        st.markdown("##### :material/auto_awesome: 个性化学习资源推荐")
        if nodes and db_connected:
            default_idx = next((i for i, n in enumerate(nodes) if n.get("status") == "weak"), 0)
            node_labels = [
                f"{n.get('name', '')}（{format_node_status_zyh(n.get('status', ''))}）"
                for n in nodes
            ]
            sel_col, badge_col = st.columns([3, 2], vertical_alignment="bottom")
            with sel_col:
                chosen_label = st.selectbox(
                    "选择知识点查看对应推荐资源",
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
                with st.grid(2, gap="medium"):
                    for item in rec_items:
                        with st.container(border=True, height="stretch"):
                            st.markdown(f"**{item.get('title', '')}**")
                            tags_md = " ".join(
                                f":gray-badge[{format_tag_cn_zyh(t)}]"
                                for t in (item.get("tags") or [])[:3]
                            )
                            st.markdown(
                                f"{format_source_badge_md_zyh(item.get('source', ''))} "
                                f":orange-badge[质量分 {item.get('quality_score', 0)}] {tags_md}"
                            )
                            st.caption(sanitize_resource_desc_zyh(str(item.get("description", "")), max_len=100))
                            st.space("stretch")
                            url = str(item.get("url", ""))
                            if url.startswith(("http://", "https://")):
                                st.link_button(
                                    "访问学习资源",
                                    url,
                                    icon=":material/open_in_new:",
                                    width="content",
                                )
            else:
                st.caption("该学科暂无可推荐资源，可前往「多源资源库」检索 GitHub 或导入学习资料。")
        else:
            st.caption("连接本地数据库后将根据节点掌握度自动匹配入门或实战资源。")


@st.fragment
def render_dashboard_detail_fragment_zyh(
    subject: str,
    nodes: list[dict[str, Any]],
    tasks: list[dict[str, Any]],
    quiz_history: list[dict[str, Any]],
    db_connected: bool,
) -> None:
    """局部刷新分区视图：在知识拓扑与明细、资源推荐、自测走势与全科负荷分析间秒切。"""
    pal = get_chart_palette_zyh()
    tab_key = f"dash_detail_tab_{subject}"
    pending_tab = st.session_state.pop("pending_dash_detail_tab", None)
    if pending_tab in ("知识图谱与复习参数", "个性化资源推荐", "自测正确率走势", "学习投入与全科对比"):
        st.session_state[tab_key] = pending_tab
    pending_rec_node = st.session_state.pop("pending_dash_rec_node", None)
    if pending_rec_node:
        node_labels_map = {
            str(n.get("name", "")): f"{n.get('name', '')}（{format_node_status_zyh(n.get('status', ''))}）"
            for n in nodes
        }
        if pending_rec_node in node_labels_map:
            st.session_state[f"dash_rec_node_{subject}"] = node_labels_map[pending_rec_node]

    section = st.segmented_control(
        "详细分析视图",
        options=["知识图谱与复习参数", "个性化资源推荐", "自测正确率走势", "学习投入与全科对比"],
        default="知识图谱与复习参数",
        format_func=lambda s: {
            "知识图谱与复习参数": ":material/hub: 知识图谱与复习参数",
            "个性化资源推荐": ":material/auto_awesome: 个性化资源推荐",
            "自测正确率走势": ":material/trending_up: 自测正确率走势",
            "学习投入与全科对比": ":material/bar_chart: 学习投入与全科对比",
        }.get(s, s),
        required=True,
        label_visibility="collapsed",
        key=tab_key,
    )

    if section == "知识图谱与复习参数":
        with st.container(border=True):
            st.markdown("##### :material/hub: 知识前置依赖拓扑图（DAG 实时学情）")
            st.caption(
                "点击任意节点即可查看详情、直达刷题或查阅专属推荐资料（支持拖拽缩放与悬停聚焦）："
                " :green-badge[已掌握]  :blue-badge[学习中]  :red-badge[薄弱待补]  :gray-badge[未开始]"
            )
            if nodes:
                dag_opt = build_dag_figure_zyh(nodes)
                dag_event = st.echarts_chart(
                    dag_opt,
                    height=245,
                    on_select="rerun",
                    key=f"dash_dag_chart_{subject}",
                    alt=f"{subject}知识点前置依赖有向无环拓扑图",
                )
                picked_node = extract_selected_dag_node_zyh(dag_event, dag_opt, nodes)
                if picked_node:
                    p_name = str(picked_node.get("name", ""))
                    p_status = format_node_status_zyh(str(picked_node.get("status", "pending")))
                    p_pres = "、".join(picked_node.get("prerequisites") or []) or "起始节点"
                    p_ef = round(float(picked_node.get("ef", 2.5)), 2)
                    p_next = picked_node.get("next_review_date") or "未开始"
                    with st.container(border=True):
                        c_spot, c_rec, c_go = st.columns([3.2, 1.15, 1.15], vertical_alignment="center")
                        with c_spot:
                            st.markdown(
                                f":blue-badge[:material/ads_click: 已选中节点]  **{p_name}**  "
                                f":gray-badge[{p_status}]  :gray-badge[前置：{p_pres}]  "
                                f":gray-badge[EF {p_ef:.2f}]  :gray-badge[下次复习：{p_next}]"
                            )
                            if picked_node.get("description"):
                                st.caption(str(picked_node.get("description")))
                        with c_rec:
                            if st.button(
                                "看推荐资料",
                                icon=":material/auto_awesome:",
                                width="stretch",
                                key=f"dag_spot_rec_{subject}_{p_name}",
                            ):
                                st.session_state["pending_dash_rec_node"] = p_name
                                st.session_state["pending_dash_detail_tab"] = "个性化资源推荐"
                                st.rerun()
                        with c_go:
                            if st.button(
                                f"刷题：{p_name[:6]}",
                                icon=":material/quiz:",
                                type="primary",
                                width="stretch",
                                key=f"dag_spot_quiz_{subject}_{p_name}",
                            ):
                                st.session_state["pending_quiz_node"] = p_name
                                st.session_state["pending_quiz_view"] = "在线自测"
                                st.session_state["pending_switch_page"] = "AI 刷题与错题本"
                                st.rerun(scope="app")

                cp = load_critical_path_zyh(nodes)
                if cp.get("path") and not cp.get("has_cycle"):
                    chain_txt = " → ".join(cp["path"])
                    st.caption(
                        f":violet-badge[:material/route: DAG 关键路径] 理论最长前置依赖链路共 **{cp['total_hours']:g}h**：{chain_txt}"
                    )
            else:
                st.caption("暂无知识点拓扑数据。")

            st.space("small")
            st.markdown("##### :material/account_tree: 知识点明细与 SM-2 复习参数")
            st.caption("未开始学习的节点暂不计算衰减曲线；完成首次自测后自动生成 SM-2 复习周期")
            if nodes:
                rows = []
                for n in nodes:
                    prereq = "、".join(n.get("prerequisites") or []) or "起始节点"
                    status = str(n.get("status", "pending"))
                    ef_val = float(n.get("ef", 2.5))
                    iv_val = int(n.get("interval_days", 1))
                    last_rev = str(n.get("last_reviewed_at") or "")
                    is_started = status != "pending" and bool(last_rev)
                    if is_started:
                        mini_curve = [
                            pt["retention"]
                            for pt in load_retention_curve_zyh(
                                ef_val, iv_val, days_ahead=10, last_reviewed_at=last_rev
                            )
                        ]
                        today_ret: float | None = mini_curve[0] if mini_curve else None
                    else:
                        mini_curve = []
                        today_ret = None
                    rows.append(
                        {
                            "知识点": n.get("name", ""),
                            "前置依赖": prereq,
                            "状态": [format_node_status_zyh(status)],
                            "今日保留率": f"{today_ret:.1f}%" if today_ret is not None else "-",
                            "上次正确率": int(round(float(n.get("last_score", 0)) * 100)) if is_started else None,
                            "10天衰减": mini_curve,
                            "EF": round(ef_val, 2),
                            "间隔": f"{iv_val}天" if is_started else "-",
                            "下次复习日": n.get("next_review_date") or "-",
                        }
                    )
                st.dataframe(
                    pd.DataFrame(rows),
                    hide_index=True,
                    width="stretch",
                    key=f"dash_nodes_df_{subject}",
                    alt=f"{subject}知识点前置依赖与SM-2参数明细表",
                    column_config={
                        "知识点": st.column_config.TextColumn("知识点", width="small"),
                        "前置依赖": st.column_config.TextColumn("前置依赖", width="small"),
                        "状态": st.column_config.MultiselectColumn(
                            "状态",
                            width="small",
                            options=["已掌握", "学习中", "薄弱待补", "未开始"],
                            color=[pal["mastered"], pal["learning"], pal["weak"], "#94A3B8"],
                        ),
                        "今日保留率": st.column_config.TextColumn("今日保留率", width="small"),
                        "上次正确率": st.column_config.ProgressColumn(
                            "上次正确率",
                            width="small",
                            min_value=0,
                            max_value=100,
                            format="%d%%",
                        ),
                        "10天衰减": st.column_config.LineChartColumn(
                            "未来10天",
                            width="small",
                            y_min=0,
                            y_max=100,
                        ),
                        "EF": st.column_config.NumberColumn("EF", width="small", format="%.2f"),
                        "间隔": st.column_config.TextColumn("间隔", width="small"),
                        "下次复习日": st.column_config.TextColumn("下次复习日", width="small"),
                    },
                )
            else:
                st.caption("当前学科暂无知识点，请前往「动态学习规划」生成学习路线。")

    elif section == "个性化资源推荐":
        render_dashboard_recs_panel_zyh(subject, nodes, db_connected)

    elif section == "自测正确率走势":
        with st.container(border=True):
            st.markdown("##### :material/trending_up: 近期自测正确率走势")
            st.caption(f"正确率低于 {int(QUIZ_WEAK_THRESHOLD * 100)}% 将自动重置复习间隔并插入次日补弱任务")
            if quiz_history:
                st.echarts_chart(
                    build_quiz_trend_figure_zyh(quiz_history),
                    height=280,
                    alt=f"{subject}近期自测正确率变化趋势图",
                )
            else:
                st.info("暂无历史自测记录，完成一次在线自测后将在此绘制成绩走势。", icon=":material/info:")

    else:
        g_stats = load_global_study_stats_zyh()
        daily_hrs = float(st.session_state.get("daily_hours", 2.0))
        c_cmp, c_load = st.columns(2, gap="medium")
        with c_cmp:
            with st.container(border=True):
                st.markdown("##### :material/leaderboard: 全学科能力与掌握度横向对比")
                st.caption(
                    f"全站共 {g_stats['subject_count']} 门学科 · 综合掌握率 {g_stats['global_mastery_pct']}% · "
                    f"累计打卡 {g_stats['total_done_hours']:g}h"
                )
                st.echarts_chart(
                    build_subject_comparison_figure_zyh(g_stats),
                    height=280,
                    alt="全站各学科掌握率与平均自测正确率对比图",
                )
        with c_load:
            with st.container(border=True):
                st.markdown(f"##### :material/stacked_bar_chart: 《{subject}》每日学时负荷分布")
                st.caption("堆叠展示每日已完成与待完成任务学时，橙色虚线为当前每日学时预算上限")
                st.echarts_chart(
                    build_daily_workload_figure_zyh(tasks, daily_hours=daily_hrs),
                    height=280,
                    alt=f"{subject}每日学习学时负荷与完成进度分布图",
                )

        if db_connected:
            forecast_rows = load_review_forecast_zyh(subject="", days=7)
            if forecast_rows:
                peak_row = max(forecast_rows, key=lambda r: int(r.get("due_count", 0)))
                with st.container(border=True):
                    st.markdown("##### :material/event_upcoming: 未来 7 天全站复习压力预测（SM-2 积压预警）")
                    st.caption(
                        f"假设期间暂未复习时的每日待复习积压走势；预计高峰日为 **{peak_row.get('date', '')}**"
                        f"（积压 **{peak_row.get('due_count', 0)}** 个节点），建议提前分摊复习。"
                    )
                    st.echarts_chart(
                        build_review_forecast_figure_zyh(forecast_rows),
                        height=220,
                        alt="未来7天全站每日高危遗忘与到期复习节点积压预测图",
                    )

        per_rows = g_stats.get("per_subject") or []
        if per_rows:
            with st.container(border=True):
                st.markdown("##### :material/table_chart: 全学科汇总指标明细")
                summary_df = pd.DataFrame(
                    [
                        {
                            "学科": r["subject"],
                            "掌握进度": int(round(r["mastery_pct"])),
                            "已掌握/总计": f"{r['mastered_count']}/{r['node_count']}",
                            "薄弱/待复习": f"{r['weak_count']} / {r['due_count']}",
                            "平均熟练度 EF": r["avg_ef"],
                            "平均正确率": int(round(r["avg_quiz_pct"])),
                            "累计投入学时": f"{r['done_hours']:g}h",
                        }
                        for r in per_rows
                    ]
                )
                st.dataframe(
                    summary_df,
                    hide_index=True,
                    width="stretch",
                    key="dash_global_summary_df",
                    alt="全站各学科学习进度与复习状态汇总表",
                    column_config={
                        "掌握进度": st.column_config.ProgressColumn("掌握进度", min_value=0, max_value=100, format="%d%%"),
                        "平均正确率": st.column_config.ProgressColumn("平均正确率", min_value=0, max_value=100, format="%d%%"),
                        "平均熟练度 EF": st.column_config.NumberColumn("平均 EF", format="%.2f"),
                    },
                )


@st.fragment
def render_global_due_fragment_zyh(subject: str) -> None:
    """局部刷新片段：展开或折叠跨学科全局遗忘预警时仅局部刷新，不重绘看板图表。"""
    global_due = load_global_due_reviews_zyh()
    if not global_due:
        return
    other_due = [d for d in global_due if d.get("subject") != subject]
    global_exp = st.expander(
        f"跨学科全局遗忘预警（全站共 {len(global_due)} 个待复习，含其他学科 {len(other_due)} 个）",
        icon=":material/public:",
        expanded=False,
        on_change="rerun",
    )
    if global_exp.open:
        with global_exp:
            st.caption("按当前记忆保留率从低到高排序，支持一键跨学科直达刷题复习。")
            for g_idx, item in enumerate(global_due[:8]):
                item_subj = str(item.get("subject", ""))
                item_name = str(item.get("name", ""))
                ret_val = item.get("current_retention", 0)
                st_cn = format_node_status_zyh(str(item.get("status", "")))
                with st.container(border=True):
                    c_info, c_go = st.columns([4.2, 1.3], vertical_alignment="center")
                    with c_info:
                        st.markdown(
                            f":blue-badge[{item_subj}]  **{item_name}**  "
                            f":orange-badge[保留率 {ret_val}%]  :gray-badge[{st_cn}]"
                        )
                    with c_go:
                        if st.button(
                            "切换并刷题",
                            icon=":material/arrow_forward:",
                            key=f"global_due_go_{g_idx}_{item_subj}_{item_name}",
                            width="stretch",
                        ):
                            st.session_state["pending_switch_subject"] = item_subj
                            st.session_state["pending_quiz_node"] = item_name
                            st.session_state["pending_quiz_view"] = "在线自测"
                            st.session_state["pending_switch_page"] = "AI 刷题与错题本"
                            st.rerun(scope="app")


def render_dashboard_page_zyh(
    subject: str,
    nodes: list[dict[str, Any]],
    tasks: list[dict[str, Any]],
    quiz_history: list[dict[str, Any]],
    db_connected: bool = False,
) -> None:
    """渲染清爽直观的双模学情总览看板页面。"""
    g_overview = load_global_study_stats_zyh() if db_connected else {}
    streak_days = int(g_overview.get("streak_days", 0)) if g_overview else 0
    done_hrs_all = float(g_overview.get("total_done_hours", 0.0)) if g_overview else 0.0
    badges = (
        [
            ("数据实时同步", ":material/database:", "green"),
            (f"连续活跃 {streak_days} 天" if streak_days > 0 else "SM-2 遗忘曲线", ":material/local_fire_department:", "blue"),
            (f"累计打卡 {done_hrs_all:g}h" if done_hrs_all > 0 else "学情智能推荐", ":material/auto_awesome:", "violet"),
        ]
        if db_connected
        else [("离线演示模式", ":material/cloud_off:", "orange")]
    )
    render_page_header_zyh(
        title=f"学情总览看板 · {subject}",
        subtitle="一眼掌握知识进度、遗忘预警与今日最优先的学习行动",
        icon=":material/dashboard:",
        badges=badges,
    )

    due_nodes = load_due_reviews_zyh(subject) if db_connected else []
    total = len(nodes)
    mastered_cnt = sum(1 for n in nodes if n.get("status") == "mastered")
    weak_cnt = sum(1 for n in nodes if n.get("status") == "weak")
    done_tasks = sum(1 for t in tasks if t.get("completed"))
    pending_tasks = len(tasks) - done_tasks

    recent_quizzes = quiz_history[:10]
    avg_score = (
        int(round(sum(float(q.get("score_rate", 0)) for q in recent_quizzes) / len(recent_quizzes) * 100))
        if recent_quizzes
        else 0
    )

    with st.grid(4, gap="medium"):
        st.metric(
            "知识掌握进度",
            f"{int(mastered_cnt / total * 100) if total else 0}%",
            delta=f"已掌握 {mastered_cnt} / {total} 个",
            delta_color="off",
            delta_arrow="off",
            icon=":material/verified:",
            border=True,
            height="stretch",
        )
        st.metric(
            "待复习 / 预警节点",
            f"{len(due_nodes)} 个",
            delta=f"含薄弱 {weak_cnt} 个" if weak_cnt else "状态健康",
            delta_color="inverse" if weak_cnt else "off",
            delta_arrow="off",
            icon=":material/notifications_active:",
            border=True,
            height="stretch",
        )
        st.metric(
            "待完成日程任务",
            f"{pending_tasks} 项",
            delta=f"已完成 {done_tasks} 项",
            delta_color="off",
            delta_arrow="off",
            icon=":material/task_alt:",
            border=True,
            height="stretch",
        )
        st.metric(
            "近 10 次平均正确率",
            f"{avg_score}%" if recent_quizzes else "暂无",
            delta=f"共完成 {len(quiz_history)} 次自测",
            delta_color="off",
            delta_arrow="off",
            icon=":material/insights:",
            border=True,
            height="stretch",
        )

    urgent_node = due_nodes[0] if due_nodes else next((n for n in nodes if n.get("status") != "mastered"), None)
    with st.container(border=True):
        act_info, act_btn1, act_btn2 = st.columns([3.0, 1.5, 1.3], vertical_alignment="center")
        with act_info:
            if due_nodes:
                due_summary = "、".join(
                    f"**{d.get('name', '')}**（保留率 {d.get('current_retention', 0)}%）"
                    for d in due_nodes[:3]
                )
                st.markdown(f":orange-badge[:material/priority_high: 今日优先建议]  建议先复习巩固：{due_summary}")
            elif urgent_node:
                st.markdown(
                    f":green-badge[:material/play_arrow: 下一学习目标]  当前记忆状态良好，建议继续推进 **{urgent_node.get('name', '')}**"
                )
            else:
                st.markdown(":green-badge[:material/emoji_events: 全部达成]  本学科全部知识点已掌握，可前往规划器开启新学科！")
        with act_btn1:
            if urgent_node:
                target_name = str(urgent_node.get("name", ""))
                if st.button(
                    f"立即刷题：{target_name[:8]}",
                    icon=":material/quiz:",
                    type="primary",
                    width="stretch",
                    key=f"dash_cta_quiz_{subject}",
                ):
                    st.session_state["pending_quiz_node"] = target_name
                    st.session_state["pending_quiz_view"] = "在线自测"
                    st.session_state["pending_switch_page"] = "AI 刷题与错题本"
                    st.rerun()
        with act_btn2:
            if st.button(
                "查看今日日程",
                icon=":material/calendar_month:",
                width="stretch",
                key=f"dash_cta_plan_{subject}",
            ):
                st.session_state["pending_switch_page"] = "动态学习规划"
                st.rerun()

    if db_connected:
        render_global_due_fragment_zyh(subject)

    st.space("small")
    col_left, col_right = st.columns([3, 2], gap="medium")
    with col_left:
        with st.container(border=True):
            st.markdown("##### :material/show_chart: 未来 14 天记忆保留率预测（SM-2）")
            st.caption(
                f"今日(D+0)已按距上次复习天数折算当前保留率；虚线为薄弱项，跌破 {RETENTION_ALERT_THRESHOLD}% 自动优先复习"
            )
            st.echarts_chart(
                build_retention_figure_zyh(nodes),
                height=310,
                alt=f"{subject}知识点未来14天SM-2记忆保留率预测曲线",
            )
    with col_right:
        with st.container(border=True):
            st.markdown("##### :material/donut_large: 知识点掌握状态分布")
            st.caption(f"当前学科共 {total} 个核心节点，按前置依赖顺序组织")
            st.echarts_chart(
                build_mastery_figure_zyh(nodes),
                height=310,
                alt=f"{subject}知识点掌握状态环形分布图",
            )

    st.space("small")
    render_dashboard_detail_fragment_zyh(subject, nodes, tasks, quiz_history, db_connected)
