# -*- coding: utf-8 -*-
"""
多源资源库页面（赵殷昊维护）。
采用现代搜索卡片布局：底部对齐聚合搜索栏、分段控制器快速筛选、语义徽章资源卡片、
原生链接按钮、本地笔记导入与 AI 中文导读。所有自定义函数严格以 _zyh 结尾。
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
from ui.styles import format_source_badge_md_zyh, render_page_header_zyh


def render_resources_page_zyh(
    subject: str, resources: list[dict[str, Any]], db_connected: bool = False
) -> None:
    """渲染多源计算机学习资源检索、本地导入与 AI 导读页面。"""
    render_page_header_zyh(
        title=f"多源学习资源库 · {subject}",
        subtitle="支持任意计算机关键词 GitHub 实时抓取、热度与活跃度加权排序、断网本地缓存与 AI 导读",
        icon=":material/explore:",
        badges=[
            ("GitHub API + 缓存兜底", ":material/hub:", "violet"),
            ("笔记实时持久化" if db_connected else "Mock 模式", ":material/bookmark:", "green" if db_connected else "orange"),
        ],
    )

    with st.expander("导入本地笔记或收藏网页资源", icon=":material/upload_file:"):
        with st.form(key=f"add_resource_form_{subject}"):
            r_title = st.text_input("资源标题", placeholder="例如：操作系统实验一复习笔记")
            r_url = st.text_input("资源链接（本地笔记可留空自动生成标识）", placeholder="https://github.com/...")
            c_src, c_diff = st.columns(2)
            r_source = c_src.selectbox("来源类型", ["local_note", "curated", "github"])
            r_diff = c_diff.selectbox("难度分级", ["beginner", "intermediate", "advanced"])
            r_tags = st.text_input("标签（逗号分隔）", value="tutorial, 笔记")
            r_desc = st.text_area("资源简介或笔记正文", height=80)
            uploaded_md = st.file_uploader("可选：上传本地 .md / .txt 笔记文件", type=["md", "txt"])
            submitted_add = st.form_submit_button("保存到本地资源库", icon=":material/save:", type="primary")

        if submitted_add:
            if not r_title.strip():
                st.warning("请先填写资源标题。", icon=":material/warning:")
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
                    st.success(f"已成功保存【{r_title.strip()}】到 SQLite 资源库！", icon=":material/check_circle:")
                else:
                    st.error("保存失败，请检查输入格式或数据库连接。", icon=":material/error:")

    # 现代搜索栏 + 分段筛选器卡片
    with st.container(border=True):
        s_col, b_col = st.columns([4.5, 1.3], vertical_alignment="bottom")
        with s_col:
            kw = st.text_input(
                "搜索任意计算机技术关键词",
                placeholder="例如：PyTorch、FastAPI、Redis、数据结构、Linux...",
                key="res_kw_input",
            )
        with b_col:
            trigger_live = st.button(
                "聚合搜索",
                icon=":material/search:",
                type="primary",
                width="stretch",
            )

        f1, f2 = st.columns(2, vertical_alignment="center")
        with f1:
            source_filter = st.segmented_control(
                "来源筛选",
                options=["全部", "github", "curated", "local_note"],
                default="全部",
                required=True,
                key="res_src_filter",
            )
        with f2:
            status_filter = st.segmented_control(
                "学习状态",
                options=["全部", "todo", "learning", "done"],
                default="全部",
                required=True,
                key="res_st_filter",
            )

    active_items = resources
    mode_msg = (
        "当前展示本地 SQLite 精选库；输入任意计算机关键词点击「聚合搜索」可实时检索 GitHub 并自动缓存。"
        if db_connected
        else "当前处于离线模拟模式。"
    )
    src_mode_tag = "cache"

    kw_clean = kw.strip()
    cached_pack = st.session_state.get("last_search_pack")
    from_search_pack = False
    if trigger_live:
        if not kw_clean:
            st.warning("请先输入计算机学习关键词再点击「聚合搜索」。", icon=":material/warning:")
        else:
            with st.spinner(f"正在从 GitHub 与本地缓存聚合检索「{kw_clean}」..."):
                res_pack = search_resources_bridge_zyh(
                    keyword=kw_clean, subject=subject, limit=15, prefer_live=True
                )
            st.session_state["last_search_pack"] = {"keyword": kw_clean, "pack": res_pack}
            active_items = res_pack.get("items", resources)
            src_mode_tag = res_pack.get("source_mode", "cache")
            mode_msg = res_pack.get("message", "")
            from_search_pack = True
    elif kw_clean:
        if cached_pack and cached_pack.get("keyword") == kw_clean:
            res_pack = cached_pack["pack"]
        else:
            res_pack = search_resources_bridge_zyh(
                keyword=kw_clean, subject=subject, limit=15, prefer_live=False
            )
        active_items = res_pack.get("items", resources)
        src_mode_tag = res_pack.get("source_mode", "cache")
        mode_msg = res_pack.get("message", "")
        from_search_pack = True
    else:
        st.session_state.pop("last_search_pack", None)

    shown: list[dict[str, Any]] = []
    terms = kw_clean.lower().split()
    for r in active_items:
        if source_filter and source_filter != "全部" and r.get("source") != source_filter:
            continue
        if status_filter and status_filter != "全部" and r.get("status") != status_filter:
            continue
        if terms and not from_search_pack:
            text_blob = f"{r.get('title', '')} {r.get('description', '')} {' '.join(r.get('tags', []))}".lower()
            if not all(term in text_blob for term in terms):
                continue
        shown.append(r)

    with st.container(horizontal=True, vertical_alignment="center"):
        mode_color = "green" if src_mode_tag == "live" else "blue"
        st.badge(
            "GitHub 实时" if src_mode_tag == "live" else "本地 SQLite 缓存",
            icon=":material/bolt:" if src_mode_tag == "live" else ":material/inventory_2:",
            color=mode_color,
        )
        st.caption(f"{mode_msg} · 共匹配 **{len(shown)}** 条（按综合质量分降序）")

    if not shown:
        st.warning("当前筛选条件下暂无匹配资源，可尝试清空关键词或切换筛选标签。", icon=":material/search_off:")
        return

    if "readme_guides" not in st.session_state:
        st.session_state["readme_guides"] = {}

    for idx, item in enumerate(shown):
        res_key = str(item.get("id") or item.get("url") or idx)
        with st.container(border=True):
            top_l, top_r = st.columns([4.2, 1.4], vertical_alignment="top")
            with top_l:
                st.markdown(f"#### {item.get('title', '未命名资源')}")
                stars_val = int(item.get("stars", 0) or 0)
                stars_badge = f" :orange-badge[:material/star: {stars_val:,}]" if stars_val > 0 else ""
                tags_md = " ".join(f":gray-badge[{t}]" for t in (item.get("tags") or [])[:4])
                st.markdown(
                    f"{format_source_badge_md_zyh(item.get('source', ''))}"
                    f"{stars_badge} "
                    f":blue-badge[难度: {item.get('difficulty', 'beginner')}] "
                    f":violet-badge[质量分 {item.get('quality_score', 0)}] "
                    f"{tags_md}"
                )
                st.write(item.get("description", ""))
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
                url = str(item.get("url", ""))
                if url.startswith(("http://", "https://")):
                    st.link_button("打开链接", url, icon=":material/open_in_new:", width="stretch")

            note_col, save_col, btn_col = st.columns([3.4, 1.1, 1.3], vertical_alignment="bottom")
            with note_col:
                new_note = st.text_input(
                    "学习笔记",
                    value=item.get("notes", ""),
                    key=f"res_note_{subject}_{res_key}_{idx}",
                    label_visibility="collapsed",
                    placeholder="记录本资料的学习重点、实验心得或卡壳备注...",
                )
                item["notes"] = new_note
            with save_col:
                if st.button(
                    "保存笔记",
                    icon=":material/save:",
                    key=f"res_save_{subject}_{res_key}_{idx}",
                    width="stretch",
                ):
                    res_id = item.get("id")
                    if db_connected and isinstance(res_id, int) and persist_resource_note_zyh(res_id, new_status, new_note):
                        st.toast("状态与笔记已保存至 SQLite！", icon=":material/check_circle:")
                    else:
                        st.toast("当前为临时或模拟资源，未写入数据库。", icon=":material/info:")
            with btn_col:
                if st.button(
                    "AI 中文导读",
                    icon=":material/auto_awesome:",
                    key=f"res_ai_{subject}_{res_key}_{idx}",
                    width="stretch",
                ):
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
                with st.expander(f"中文导读（{mode_badge}）", icon=":material/menu_book:", expanded=True):
                    st.markdown(g_pack.get("guide_md", ""))
                    if g_pack.get("message"):
                        st.caption(g_pack["message"])
