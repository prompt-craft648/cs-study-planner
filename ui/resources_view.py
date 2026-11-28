# -*- coding: utf-8 -*-
"""
多源资源库页面（赵殷昊维护）。
展示 GitHub 开源项目、内置中文精选与本地笔记，支持检索筛选、备注保存与 AI 中文导读入口。
"""

from typing import Any
import streamlit as st

from services.data_bridge import persist_resource_note_zyh


def render_resources_page_zyh(
    subject: str, resources: list[dict[str, Any]], db_connected: bool = False
) -> None:
    """渲染多源计算机学习资源检索与管理页面。"""
    st.subheader(f"多源学习资源库 · {subject}")
    if db_connected:
        st.info("当前数据源：`SQLite 本地精选库（M1 已接通，状态与笔记可真实持久化）`；待阶段三接入 `core/fetcher.py` 后支持 GitHub 实时检索。")
    else:
        st.info("当前数据源模式：`MOCK 模拟联调模式`（阶段三接入李政 `fetcher.py` 后将自动切换 GitHub 实时抓取 / 断网 SQLite 缓存兜底）。")

    col1, col2, col3 = st.columns([3, 1.5, 1.5])
    with col1:
        kw = st.text_input("输入计算机学习关键词", placeholder="例如：decorator、二叉树、MySQL 索引...", key="res_kw_input")
    with col2:
        source_filter = st.selectbox("来源筛选", ["全部", "github", "curated", "local_note"], key="res_src_filter")
    with col3:
        status_filter = st.selectbox("学习状态", ["全部", "todo", "learning", "done"], key="res_st_filter")

    # 内存级条件过滤（避免修改 session_state 原始列表）
    shown: list[dict[str, Any]] = []
    kw_lower = kw.strip().lower()
    for r in resources:
        if source_filter != "全部" and r.get("source") != source_filter:
            continue
        if status_filter != "全部" and r.get("status") != status_filter:
            continue
        if kw_lower:
            text_blob = f"{r.get('title', '')} {r.get('description', '')} {' '.join(r.get('tags', []))}".lower()
            if kw_lower not in text_blob:
                continue
        shown.append(r)

    st.caption(f"共匹配到 **{len(shown)}** 条精选资源（按综合质量分降序排列）")

    if not shown:
        st.warning("当前筛选条件下暂无匹配资源，可尝试清空关键词或切换筛选条件。")
        return

    for idx, item in enumerate(shown):
        with st.container(border=True):
            top_l, top_r = st.columns([4, 1.4])
            with top_l:
                st.markdown(f"**{item.get('title', '未命名资源')}**")
                tags_txt = "  ".join(f"`{t}`" for t in (item.get("tags") or []))
                st.caption(
                    f"来源: `{item.get('source', '')}` ｜ 难度: `{item.get('difficulty', '')}` ｜ "
                    f"Star: `{item.get('stars', 0)}` ｜ 质量分: **{item.get('quality_score', 0)}** ｜ {tags_txt}"
                )
                st.write(item.get("description", ""))
                if item.get("url"):
                    st.markdown(f"链接：`{item['url']}`")
            with top_r:
                status_opts = ["todo", "learning", "done"]
                cur_status = item.get("status", "todo")
                cur_idx = status_opts.index(cur_status) if cur_status in status_opts else 0
                new_status = st.selectbox(
                    "状态",
                    status_opts,
                    index=cur_idx,
                    key=f"res_status_{item.get('id', idx)}",
                )
                item["status"] = new_status

            note_col, save_col, btn_col = st.columns([3.2, 1.1, 1.2])
            with note_col:
                new_note = st.text_input(
                    "学习笔记",
                    value=item.get("notes", ""),
                    key=f"res_note_{subject}_{item.get('id', idx)}_{idx}",
                    label_visibility="collapsed",
                    placeholder="记录学习重点或卡壳笔记...",
                )
                item["notes"] = new_note
            with save_col:
                if st.button("保存笔记", key=f"res_save_{subject}_{item.get('id', idx)}_{idx}", use_container_width=True):
                    res_id = item.get("id")
                    if db_connected and isinstance(res_id, int) and persist_resource_note_zyh(res_id, new_status, new_note):
                        st.success("已保存至 SQLite")
                    else:
                        st.warning("当前为模拟数据或保存失败，未写入数据库。")
            with btn_col:
                if st.button("AI 中文导读", key=f"res_ai_{subject}_{item.get('id', idx)}_{idx}", use_container_width=True):
                    st.toast("阶段三接入 `services/ai_helper.py` 后将自动生成该仓库 README 中文导读与学习顺序！")
