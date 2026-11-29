# -*- coding: utf-8 -*-
"""
多源资源库页面（赵殷昊维护）。
集成多源资源检索桥接、本地笔记/网页导入、状态笔记持久化与 AI README 中文导读。
"""

from datetime import date
from typing import Any
import streamlit as st

from services.ai_helper import generate_readme_guide_zyh
from services.data_bridge import (
    add_local_resource_zyh,
    persist_resource_note_zyh,
    search_resources_bridge_zyh,
)


def render_resources_page_zyh(
    subject: str, resources: list[dict[str, Any]], db_connected: bool = False
) -> None:
    """渲染多源计算机学习资源检索、本地导入与 AI 导读页面。"""
    st.subheader(f"多源学习资源库 · {subject}")

    with st.expander("导入本地笔记或收藏网页资源"):
        with st.form(key=f"add_resource_form_{subject}"):
            r_title = st.text_input("资源标题", placeholder="例如：操作系统实验一复习笔记")
            r_url = st.text_input("资源链接（本地笔记可留空自动生成标识）", placeholder="https://github.com/...")
            c_src, c_diff = st.columns(2)
            r_source = c_src.selectbox("来源类型", ["local_note", "curated", "github"])
            r_diff = c_diff.selectbox("难度分级", ["beginner", "intermediate", "advanced"])
            r_tags = st.text_input("标签（逗号分隔）", value="tutorial, 笔记")
            r_desc = st.text_area("资源简介或笔记正文", height=80)
            uploaded_md = st.file_uploader("可选：上传本地 .md / .txt 笔记文件", type=["md", "txt"])
            submitted_add = st.form_submit_button("保存到本地资源库")

        if submitted_add:
            if not r_title.strip():
                st.warning("请先填写资源标题。")
            else:
                file_text = ""
                if uploaded_md is not None:
                    try:
                        file_text = uploaded_md.read().decode("utf-8", errors="ignore")[:800]
                    except Exception:
                        file_text = ""
                final_desc = (r_desc.strip() + ("\n" + file_text if file_text else "")).strip()
                final_url = r_url.strip() or f"local://notes/{subject}/{r_title.strip()}"
                tag_list = [t.strip() for t in r_tags.replace("，", ",").split(",") if t.strip()] or ["local_note"]
                new_item = {
                    "title": r_title.strip(),
                    "url": final_url,
                    "source": r_source,
                    "subject": subject,
                    "description": final_desc or "用户自定义导入学习资料",
                    "stars": 0,
                    "language": "中文",
                    "difficulty": r_diff,
                    "tags": tag_list,
                    "quality_score": 90.0,
                    "status": "todo",
                    "notes": "",
                    "updated_at": date.today().isoformat(),
                }
                if add_local_resource_zyh(new_item) > 0:
                    st.success(f"已成功保存【{r_title.strip()}】到 SQLite 资源库！")
                else:
                    st.error("保存失败，请检查输入格式或数据库连接。")

    col1, col2, col3, col4 = st.columns([2.8, 1.3, 1.3, 1.1])
    with col1:
        kw = st.text_input("输入计算机学习关键词", placeholder="例如：Python、算法、SQL...", key="res_kw_input")
    with col2:
        source_filter = st.selectbox("来源筛选", ["全部", "github", "curated", "local_note"], key="res_src_filter")
    with col3:
        status_filter = st.selectbox("学习状态", ["全部", "todo", "learning", "done"], key="res_st_filter")
    with col4:
        st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
        trigger_live = st.button("聚合搜索", use_container_width=True)

    active_items = resources
    mode_msg = (
        "当前数据源：`SQLite 本地精选库`；输入任意计算机关键词后点击「聚合搜索」可实时抓取 GitHub 高星仓库，断网或限流时自动切本地缓存。"
        if db_connected
        else "当前数据源模式：`MOCK 模拟联调模式`"
    )

    kw_clean = kw.strip()
    cached_pack = st.session_state.get("last_search_pack")
    from_search_pack = False
    if trigger_live:
        if not kw_clean:
            st.warning("请先输入计算机学习关键词再点击「聚合搜索」。")
        else:
            with st.spinner(f"正在从 GitHub 与本地缓存聚合检索「{kw_clean}」..."):
                res_pack = search_resources_bridge_zyh(
                    keyword=kw_clean, subject=subject, limit=15, prefer_live=True
                )
            st.session_state["last_search_pack"] = {"keyword": kw_clean, "pack": res_pack}
            active_items = res_pack.get("items", resources)
            mode_msg = f"检索模式：`{res_pack.get('source_mode', 'cache')}` ｜ {res_pack.get('message', '')}"
            from_search_pack = True
    elif kw_clean:
        if cached_pack and cached_pack.get("keyword") == kw_clean:
            res_pack = cached_pack["pack"]
        else:
            res_pack = search_resources_bridge_zyh(
                keyword=kw_clean, subject=subject, limit=15, prefer_live=False
            )
        active_items = res_pack.get("items", resources)
        mode_msg = f"检索模式：`{res_pack.get('source_mode', 'cache')}` ｜ {res_pack.get('message', '')}"
        from_search_pack = True
    else:
        st.session_state.pop("last_search_pack", None)

    st.info(mode_msg)

    shown: list[dict[str, Any]] = []
    terms = kw_clean.lower().split()
    for r in active_items:
        if source_filter != "全部" and r.get("source") != source_filter:
            continue
        if status_filter != "全部" and r.get("status") != status_filter:
            continue
        if terms and not from_search_pack:
            text_blob = f"{r.get('title', '')} {r.get('description', '')} {' '.join(r.get('tags', []))}".lower()
            if not all(term in text_blob for term in terms):
                continue
        shown.append(r)

    st.caption(f"共匹配到 **{len(shown)}** 条精选资源（按综合质量分降序排列）")
    if not shown:
        st.warning("当前筛选条件下暂无匹配资源，可尝试清空关键词或点击上方导入本地资料。")
        return

    if "readme_guides" not in st.session_state:
        st.session_state["readme_guides"] = {}

    for idx, item in enumerate(shown):
        res_key = str(item.get("id") or item.get("url") or idx)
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
                    key=f"res_status_{subject}_{res_key}_{idx}",
                )
                item["status"] = new_status

            note_col, save_col, btn_col = st.columns([3.2, 1.1, 1.2])
            with note_col:
                new_note = st.text_input(
                    "学习笔记",
                    value=item.get("notes", ""),
                    key=f"res_note_{subject}_{res_key}_{idx}",
                    label_visibility="collapsed",
                    placeholder="记录学习重点或卡壳笔记...",
                )
                item["notes"] = new_note
            with save_col:
                if st.button("保存笔记", key=f"res_save_{subject}_{res_key}_{idx}", use_container_width=True):
                    res_id = item.get("id")
                    if db_connected and isinstance(res_id, int) and persist_resource_note_zyh(res_id, new_status, new_note):
                        st.success("已保存至 SQLite")
                    else:
                        st.warning("当前为临时或模拟资源，未写入数据库。")
            with btn_col:
                if st.button("AI 中文导读", key=f"res_ai_{subject}_{res_key}_{idx}", use_container_width=True):
                    with st.spinner("正在生成中文导读..."):
                        guide_res = generate_readme_guide_zyh(
                            item,
                            api_key=st.session_state.get("ai_api_key", ""),
                            base_url=st.session_state.get("ai_base_url", ""),
                            model=st.session_state.get("ai_model", ""),
                        )
                        st.session_state["readme_guides"][res_key] = guide_res

            if res_key in st.session_state["readme_guides"]:
                g_pack = st.session_state["readme_guides"][res_key]
                mode_badge = "AI 实时生成" if g_pack.get("mode") == "ai" else "离线结构化兜底"
                with st.expander(f"查看中文导读（{mode_badge}）", expanded=True):
                    st.markdown(g_pack.get("guide_md", ""))
                    if g_pack.get("message"):
                        st.caption(g_pack["message"])
