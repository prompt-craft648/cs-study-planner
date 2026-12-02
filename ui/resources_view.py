# -*- coding: utf-8 -*-
"""
多源资源库页面（赵殷昊维护）。
支持当前学科 / 全部资源库切换、GitHub 跨学科资源一键归入当前学科以联动 M2 智能推荐、
全中文筛选枚举、状态与笔记持久化、资源删除、本地笔记导入与 AI 中文导读。
所有自定义函数严格以 _zyh 结尾。
"""

from datetime import date
from typing import Any
import streamlit as st

from services.ai_helper import generate_readme_guide_zyh
from services.data_bridge import (
    add_local_resource_zyh,
    assign_resource_subject_zyh,
    delete_resource_zyh,
    load_resources_zyh,
    persist_resource_note_zyh,
    search_resources_bridge_zyh,
)
from ui.styles import (
    format_difficulty_cn_zyh,
    format_resource_status_cn_zyh,
    format_source_badge_md_zyh,
    format_source_cn_zyh,
    render_page_header_zyh,
    sanitize_badge_text_zyh,
    sanitize_resource_desc_zyh,
)


def render_resources_page_zyh(
    subject: str, resources: list[dict[str, Any]], db_connected: bool = False
) -> None:
    """渲染多源计算机学习资源检索、归类管理、删除、本地导入与 AI 导读页面。"""
    render_page_header_zyh(
        title=f"多源学习资源库 · {subject}",
        subtitle="支持任意计算机关键词 GitHub 实时抓取、一键归入当前学科联动推荐、断网缓存与 AI 中文导读",
        icon=":material/explore:",
        badges=[
            ("GitHub API + 缓存兜底", ":material/hub:", "violet"),
            ("笔记与归类实时持久化" if db_connected else "Mock 模式", ":material/bookmark:", "green" if db_connected else "orange"),
        ],
    )

    with st.expander("导入本地笔记或收藏网页资源", icon=":material/upload_file:"):
        with st.form(key=f"add_resource_form_{subject}"):
            r_title = st.text_input("资源标题", placeholder="例如：操作系统实验一复习笔记")
            r_url = st.text_input("资源链接（本地笔记可留空自动生成标识）", placeholder="https://github.com/...")
            c_src, c_diff = st.columns(2)
            r_source = c_src.selectbox(
                "来源类型",
                ["local_note", "curated", "github"],
                format_func=format_source_cn_zyh,
            )
            r_diff = c_diff.selectbox(
                "难度分级",
                ["beginner", "intermediate", "advanced"],
                format_func=format_difficulty_cn_zyh,
            )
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
                    except (OSError, UnicodeDecodeError):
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
                    # 本地自建笔记采用合理初始分 75.0，避免盲目压过万星开源高分项目
                    "quality_score": 75.0,
                    "status": "todo",
                    "notes": "",
                    "updated_at": date.today().isoformat(),
                }
                if add_local_resource_zyh(new_item) > 0:
                    st.toast(f"已成功保存【{r_title.strip()}】到 SQLite 资源库！", icon=":material/check_circle:")
                    st.rerun()
                else:
                    st.error("保存失败，请检查输入格式或数据库连接。", icon=":material/error:")

    # 搜索栏 + 范围与中文化枚举筛选卡片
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

        f0, f1, f2 = st.columns([1.3, 1.8, 1.8], vertical_alignment="center")
        with f0:
            scope_filter = st.segmented_control(
                "浏览范围",
                options=["当前学科", "全部资源库"],
                default="当前学科",
                required=True,
                key="res_scope_filter",
            )
        with f1:
            source_filter = st.segmented_control(
                "来源筛选",
                options=["全部", "github", "curated", "local_note"],
                default="全部",
                format_func=format_source_cn_zyh,
                required=True,
                key="res_src_filter",
            )
        with f2:
            status_filter = st.segmented_control(
                "学习状态",
                options=["全部", "todo", "learning", "done"],
                default="全部",
                format_func=format_resource_status_cn_zyh,
                required=True,
                key="res_st_filter",
            )

    base_items = load_resources_zyh(subject="") if scope_filter == "全部资源库" else resources
    active_items = base_items
    mode_msg = (
        f"当前浏览{'全部学科与历史 GitHub 缓存' if scope_filter == '全部资源库' else f'《{subject}》专属'}资源；"
        "输入任意关键词点击「聚合搜索」可实时抓取 GitHub。"
        if db_connected
        else "当前处于离线模拟模式。"
    )
    src_mode_tag = "cache"

    kw_clean = kw.strip()
    cached_pack = st.session_state.get("last_search_pack")
    from_search_pack = False
    search_target_subject = subject if scope_filter == "当前学科" else ""
    if trigger_live:
        if not kw_clean:
            st.warning("请先输入计算机学习关键词再点击「聚合搜索」。", icon=":material/warning:")
        else:
            with st.spinner(f"正在从 GitHub 与本地缓存聚合检索「{kw_clean}」..."):
                res_pack = search_resources_bridge_zyh(
                    keyword=kw_clean, subject=search_target_subject, limit=15, prefer_live=True
                )
            st.session_state["last_search_pack"] = {"keyword": kw_clean, "pack": res_pack}
            active_items = res_pack.get("items", base_items)
            src_mode_tag = res_pack.get("source_mode", "cache")
            mode_msg = res_pack.get("message", "")
            from_search_pack = True
    elif kw_clean:
        if cached_pack and cached_pack.get("keyword") == kw_clean:
            res_pack = cached_pack["pack"]
        else:
            res_pack = search_resources_bridge_zyh(
                keyword=kw_clean, subject=search_target_subject, limit=15, prefer_live=False
            )
        active_items = res_pack.get("items", base_items)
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
        st.warning("当前筛选条件下暂无匹配资源，可切换「全部资源库」或清空筛选条件重试。", icon=":material/search_off:")
        return

    if "readme_guides" not in st.session_state:
        st.session_state["readme_guides"] = {}

    for idx, item in enumerate(shown):
        res_id = item.get("id")
        res_key = str(res_id or item.get("url") or idx)
        item_subj = str(item.get("subject") or "")
        with st.container(border=True):
            top_l, top_r = st.columns([4.1, 1.5], vertical_alignment="top")
            with top_l:
                st.markdown(f"#### {item.get('title', '未命名资源')}")
                stars_val = int(item.get("stars", 0) or 0)
                stars_badge = f" :orange-badge[:material/star: {stars_val:,}]" if stars_val > 0 else ""
                subj_badge = f" :gray-badge[归属: {sanitize_badge_text_zyh(item_subj)}]" if item_subj else ""
                tags_md = " ".join(
                    f":gray-badge[{sanitize_badge_text_zyh(t)}]"
                    for t in (item.get("tags") or [])[:4]
                )
                diff_cn = format_difficulty_cn_zyh(str(item.get("difficulty", "beginner")))
                st.markdown(
                    f"{format_source_badge_md_zyh(item.get('source', ''))}"
                    f"{stars_badge} "
                    f":blue-badge[难度: {diff_cn}] "
                    f":violet-badge[质量分 {item.get('quality_score', 0)}]"
                    f"{subj_badge} {tags_md}"
                )
                clean_desc = sanitize_resource_desc_zyh(str(item.get("description", "")))
                st.caption(clean_desc)
            with top_r:
                status_opts = ["todo", "learning", "done"]
                cur_status = item.get("status", "todo")
                cur_idx = status_opts.index(cur_status) if cur_status in status_opts else 0
                new_status = st.selectbox(
                    "学习状态",
                    status_opts,
                    index=cur_idx,
                    format_func=format_resource_status_cn_zyh,
                    key=f"res_status_{subject}_{res_key}_{idx}",
                )
                item["status"] = new_status
                url = str(item.get("url", ""))
                if url.startswith(("http://", "https://")):
                    st.link_button("打开链接", url, icon=":material/open_in_new:", width="stretch")

                # 跨学科 GitHub 资源一键归入当前学科，打通 M2 推荐闭环
                if db_connected and isinstance(res_id, int) and item_subj != subject:
                    if st.button(
                        f"归入《{subject}》",
                        icon=":material/drive_file_move:",
                        key=f"res_assign_{subject}_{res_key}_{idx}",
                        width="stretch",
                    ):
                        if assign_resource_subject_zyh(res_id, subject):
                            st.session_state.pop("last_search_pack", None)
                            st.toast(f"已归入《{subject}》，现已纳入看板 M2 智能推荐！", icon=":material/check_circle:")
                            st.rerun()

            note_col, save_col, ai_col, del_col = st.columns([3.0, 1.35, 1.25, 0.7], vertical_alignment="bottom")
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
                    "保存状态与笔记",
                    icon=":material/save:",
                    key=f"res_save_{subject}_{res_key}_{idx}",
                    width="stretch",
                ):
                    if db_connected and isinstance(res_id, int) and persist_resource_note_zyh(res_id, new_status, new_note):
                        st.toast("状态与笔记已保存至 SQLite！", icon=":material/check_circle:")
                    else:
                        st.toast("当前为临时或模拟资源，未写入数据库。", icon=":material/info:")
            with ai_col:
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
            with del_col:
                if db_connected and isinstance(res_id, int):
                    with st.popover("删", icon=":material/delete:", help="删除该资源", width="stretch"):
                        st.caption("确认从本地资源库删除该条记录？")
                        if st.button(
                            "确认删除",
                            type="primary",
                            key=f"res_del_confirm_{subject}_{res_key}_{idx}",
                            width="stretch",
                        ):
                            if delete_resource_zyh(res_id):
                                st.session_state.pop("last_search_pack", None)
                                st.toast("已删除该资源记录。", icon=":material/delete:")
                                st.rerun()

            if res_key in st.session_state["readme_guides"]:
                g_pack = st.session_state["readme_guides"][res_key]
                mode_badge = "AI 实时生成" if g_pack.get("mode") == "ai" else "离线结构化兜底"
                with st.expander(f"中文导读（{mode_badge}）", icon=":material/menu_book:", expanded=True):
                    st.markdown(g_pack.get("guide_md", ""))
                    if g_pack.get("message"):
                        st.caption(g_pack["message"])
