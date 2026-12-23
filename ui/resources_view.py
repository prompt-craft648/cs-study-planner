# -*- coding: utf-8 -*-
"""
多源资源库页面（赵殷昊维护）。
性能优化版：搜索框回车直达、热词快捷探索、难度/排序多维筛选（persist_state 跨页记忆）、
原生 st.pagination 分页、单张资源卡片独立 @st.fragment 局部刷新与 on_change="ignore" 零卡顿笔记录入。
所有自定义函数严格以 _zyh 结尾。
"""

from datetime import date
import math
import os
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
    format_tag_cn_zyh,
    is_seed_disclaimer_note_zyh,
    render_page_header_zyh,
    sanitize_badge_text_zyh,
    sanitize_resource_desc_zyh,
)


def sort_search_results_by_relevance_zyh(
    items: list[dict[str, Any]], keyword: str
) -> list[dict[str, Any]]:
    """搜索结果优先展示标题/简介直接命中关键词的资源，再按质量分降序排列，避免偏题高星库霸榜。"""
    terms = [t for t in keyword.strip().lower().split() if t]
    if not terms:
        return items

    def relevance_key_zyh(row: dict[str, Any]) -> tuple[int, int, float]:
        """计算单条资源的标题命中、正文命中与质量分三级排序键。"""
        title_l = str(row.get("title", "")).lower()
        body_l = f"{row.get('description', '')} {' '.join(row.get('tags') or [])}".lower()
        title_hit = int(all(t in title_l for t in terms))
        body_hit = int(all(t in (title_l + " " + body_l) for t in terms))
        return (title_hit, body_hit, float(row.get("quality_score", 0) or 0))

    return sorted(items, key=relevance_key_zyh, reverse=True)


def sort_resources_list_zyh(
    items: list[dict[str, Any]], sort_mode: str, keyword: str = ""
) -> list[dict[str, Any]]:
    """按用户选定的排序模式（智能相关度 / 质量分最高 / 星标最多 / 难度升序）对资源列表排序。"""
    if not items:
        return []
    if sort_mode == "质量分最高":
        return sorted(
            items,
            key=lambda r: (float(r.get("quality_score", 0) or 0), int(r.get("stars", 0) or 0)),
            reverse=True,
        )
    if sort_mode == "星标最多":
        return sorted(
            items,
            key=lambda r: (int(r.get("stars", 0) or 0), float(r.get("quality_score", 0) or 0)),
            reverse=True,
        )
    if sort_mode == "难度由浅入深":
        diff_rank = {"beginner": 0, "intermediate": 1, "advanced": 2}
        return sorted(
            items,
            key=lambda r: (
                diff_rank.get(str(r.get("difficulty", "beginner")), 1),
                -float(r.get("quality_score", 0) or 0),
            ),
        )
    if keyword.strip():
        return sort_search_results_by_relevance_zyh(items, keyword)
    return list(items)


def format_difficulty_filter_zyh(diff: str) -> str:
    """将难度筛选下拉枚举映射为中文标签（支持全部选项）。"""
    if diff == "全部":
        return "全部难度"
    return format_difficulty_cn_zyh(diff)


@st.fragment
def render_resource_card_fragment_zyh(
    subject: str, item: dict[str, Any], idx: int, db_connected: bool
) -> None:
    """局部刷新片段：单张资源卡片内的笔记录入、状态切换、保存与 AI 导读均只刷本卡，绝不重绘整页。"""
    res_id = item.get("id")
    res_key = str(res_id or item.get("url") or idx)
    item_subj = str(item.get("subject") or "")
    raw_note = str(item.get("notes") or "")
    is_disclaimer = is_seed_disclaimer_note_zyh(raw_note)
    editable_note_val = "" if is_disclaimer else raw_note

    with st.container(border=True, height="stretch"):
        top_l, top_r = st.columns([3.4, 1.5], vertical_alignment="top")
        with top_l:
            st.markdown(f"##### {item.get('title', '未命名资源')}")
            stars_val = int(item.get("stars", 0) or 0)
            stars_badge = f" :orange-badge[:material/star: {stars_val:,}]" if stars_val > 0 else ""
            subj_badge = f" :gray-badge[归属: {sanitize_badge_text_zyh(item_subj)}]" if item_subj else ""
            tags_md = " ".join(
                f":gray-badge[{format_tag_cn_zyh(t)}]"
                for t in (item.get("tags") or [])[:3]
            )
            diff_cn = format_difficulty_cn_zyh(str(item.get("difficulty", "beginner")))
            status_key = f"res_status_{subject}_{res_key}_{idx}"
            live_status = str(st.session_state.get(status_key, item.get("status", "todo")))
            st_badge_color = {"done": "green", "learning": "blue"}.get(live_status, "gray")
            st.markdown(
                f"{format_source_badge_md_zyh(item.get('source', ''))}"
                f" :{st_badge_color}-badge[{format_resource_status_cn_zyh(live_status)}]"
                f"{stars_badge} "
                f":blue-badge[{diff_cn}] "
                f":violet-badge[质量 {item.get('quality_score', 0)}]"
                f"{subj_badge} {tags_md}"
            )
            st.caption(sanitize_resource_desc_zyh(str(item.get("description", "")), max_len=125))
            if is_disclaimer:
                st.caption("提示：精选静态导航资源，评分与星标为预置参考值。")
        with top_r:
            status_opts = ["todo", "learning", "done"]
            cur_status = item.get("status", "todo")
            cur_idx = status_opts.index(cur_status) if cur_status in status_opts else 0
            # on_change="ignore"：改下拉状态零重跑，点「保存」时统一提交
            new_status = st.selectbox(
                "学习状态",
                status_opts,
                index=cur_idx,
                format_func=format_resource_status_cn_zyh,
                on_change="ignore",
                label_visibility="collapsed",
                key=f"res_status_{subject}_{res_key}_{idx}",
            )
            url = str(item.get("url", ""))
            if url.startswith(("http://", "https://")):
                st.link_button("打开链接", url, icon=":material/open_in_new:", width="stretch")

            if db_connected and isinstance(res_id, int) and item_subj != subject:
                if st.button(
                    f"归入《{subject[:5]}》",
                    icon=":material/drive_file_move:",
                    key=f"res_assign_{subject}_{res_key}_{idx}",
                    width="stretch",
                ):
                    if assign_resource_subject_zyh(res_id, subject):
                        st.session_state.pop("last_search_pack", None)
                        st.toast(f"已归入《{subject}》，现已纳入看板智能推荐！", icon=":material/check_circle:")
                        st.rerun(scope="app")

        st.space("stretch")

        # on_change="ignore"：输入笔记零重跑零卡顿，仅在点击保存按钮时入库
        new_note = st.text_input(
            "学习笔记",
            value=editable_note_val,
            on_change="ignore",
            key=f"res_note_{subject}_{res_key}_{idx}",
            label_visibility="collapsed",
            placeholder="记录本资料的学习重点、实验心得或卡壳备注...",
        )

        btn_save, btn_ai, btn_del = st.columns([1.4, 1.4, 1.0], gap="small")
        with btn_save:
            if st.button(
                "保存笔记",
                icon=":material/save:",
                key=f"res_save_{subject}_{res_key}_{idx}",
                width="stretch",
            ):
                if db_connected and isinstance(res_id, int) and persist_resource_note_zyh(res_id, new_status, new_note):
                    # 同步更新内存中的搜索结果缓存，防止切筛选时读回旧状态/旧笔记
                    search_cache = st.session_state.get("last_search_pack")
                    if isinstance(search_cache, dict):
                        for cached_row in (search_cache.get("pack") or {}).get("items") or []:
                            if cached_row.get("id") == res_id:
                                cached_row["status"] = new_status
                                cached_row["notes"] = new_note
                    st.toast("状态与笔记已保存！", icon=":material/check_circle:")
                else:
                    st.toast("当前为临时或模拟资源，未写入数据库。", icon=":material/info:")
        with btn_ai:
            if st.button(
                "AI 导读",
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
                    st.session_state.setdefault("readme_guides", {})[res_key] = guide_res
        with btn_del:
            if db_connected and isinstance(res_id, int):
                with st.popover("删除", icon=":material/delete:", width="stretch"):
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
                            st.rerun(scope="app")

        if res_key in st.session_state.get("readme_guides", {}):
            g_pack = st.session_state["readme_guides"][res_key]
            mode_badge = "AI 实时生成" if g_pack.get("mode") == "ai" else "离线结构化导读"
            with st.expander(f"中文导读（{mode_badge}）", icon=":material/menu_book:", expanded=True):
                st.markdown(g_pack.get("guide_md", ""))
                if g_pack.get("message"):
                    st.caption(g_pack["message"])


@st.dialog("导入本地笔记与收藏资源", position="right", width="medium")
def open_import_resource_dialog_zyh(subject: str) -> None:
    """右侧抽屉弹窗：录入本地学习笔记或收藏网页并写入 SQLite 资源表。"""
    st.caption(f"导入后的资料将归属至当前学科《{subject}》，立即参与资源筛选与智能推荐。")
    with st.form(key=f"add_resource_form_{subject}"):
        r_title = st.text_input("资源标题（若上传了本地文件，可留空自动取文件名）", placeholder="例如：操作系统实验一复习笔记")
        r_url = st.text_input("资源链接（本地笔记可留空自动生成标识）", placeholder="https://github.com/...")
        c_src, c_diff = st.columns(2)
        r_source = c_src.selectbox(
            "来源类型",
            ["local_note", "curated", "github", "gitee"],
            format_func=format_source_cn_zyh,
        )
        r_diff = c_diff.selectbox(
            "难度分级",
            ["beginner", "intermediate", "advanced"],
            format_func=format_difficulty_cn_zyh,
        )
        r_tags = st.text_input("标签（逗号分隔）", value="教程, 笔记")
        r_desc = st.text_area("资源简介或笔记正文", height=90)
        uploaded_md = st.file_uploader("可选：导入本地 Markdown / 文本笔记（.md / .txt）", type=["md", "txt"])
        submitted_add = st.form_submit_button("保存到本地资源库", icon=":material/save:", type="primary", width="stretch")

    if submitted_add:
        auto_title = r_title.strip()
        if not auto_title and uploaded_md is not None:
            auto_title = os.path.splitext(str(getattr(uploaded_md, "name", "")))[0].strip()
        if not auto_title:
            st.warning("请先填写资源标题（或上传一个带文件名的 .md / .txt 文件）。", icon=":material/warning:")
        else:
            file_text = ""
            if uploaded_md is not None:
                try:
                    file_text = uploaded_md.read().decode("utf-8", errors="ignore")[:1200]
                except (OSError, UnicodeDecodeError):
                    file_text = ""
            final_desc = (r_desc.strip() + ("\n" + file_text if file_text else "")).strip()
            final_url = r_url.strip() or f"local://notes/{subject}/{auto_title}"
            tag_list = [t.strip() for t in r_tags.replace("，", ",").split(",") if t.strip()] or ["笔记"]
            new_item = {
                "title": auto_title,
                "url": final_url,
                "source": r_source,
                "subject": subject,
                "description": final_desc or "用户自定义导入学习资料",
                "stars": 0,
                "language": "中文",
                "difficulty": r_diff,
                "tags": tag_list,
                "quality_score": 75.0,
                "status": "todo",
                "notes": "",
                "updated_at": date.today().isoformat(),
            }
            if add_local_resource_zyh(new_item) > 0:
                st.toast(f"已成功保存【{auto_title}】到资源库！", icon=":material/check_circle:")
                st.rerun(scope="app")
            else:
                st.error("保存失败，请检查输入格式或数据库连接。", icon=":material/error:")


@st.fragment
def render_resources_browser_fragment_zyh(
    subject: str, resources: list[dict[str, Any]], db_connected: bool
) -> None:
    """局部刷新片段：聚合检索、热词快捷探索、五维筛选、原生分页与双栏等高卡片网格。"""
    pending_kw = st.session_state.pop("pending_res_kw", None)
    if isinstance(pending_kw, str):
        st.session_state["res_kw_input"] = pending_kw
    pending_scope = st.session_state.pop("pending_res_scope", None)
    if pending_scope in ("当前学科", "全部资源库"):
        st.session_state["res_scope_filter"] = pending_scope

    with st.container(border=True):
        s_form_col, imp_btn_col = st.columns([4.8, 1.2], vertical_alignment="bottom")
        with s_form_col:
            with st.form("res_search_form", border=False):
                s_col, b_col = st.columns([3.8, 1.3], vertical_alignment="bottom")
                with s_col:
                    kw = st.text_input(
                        "搜索任意计算机技术关键词",
                        type="search",
                        placeholder="例如：PyTorch、FastAPI、Redis、数据结构、Linux...",
                        key="res_kw_input",
                        persist_state="session",
                    )
                with b_col:
                    trigger_live = st.form_submit_button(
                        "聚合搜索",
                        icon=":material/search:",
                        type="primary",
                        width="stretch",
                    )
        with imp_btn_col:
            if st.button(
                "导入资料",
                icon=":material/upload_file:",
                width="stretch",
                key=f"open_import_res_btn_{subject}",
            ):
                open_import_resource_dialog_zyh(subject)

        hot_topics = ["Python", "数据结构", "MySQL", "计算机网络", "操作系统", "算法", "PyTorch", "Linux"]
        picked_hot = st.pills(
            "热门技术快捷检索",
            options=hot_topics,
            selection_mode="single",
            label_visibility="collapsed",
            key="res_hot_topic_pills",
        )
        if picked_hot and picked_hot != st.session_state.get("_last_res_hot_pill"):
            if not st.session_state.get("_last_res_hot_pill"):
                st.session_state["_prev_res_scope_before_hot"] = st.session_state.get("res_scope_filter", "当前学科")
            st.session_state["_last_res_hot_pill"] = picked_hot
            st.session_state["pending_res_kw"] = picked_hot
            st.session_state["pending_res_scope"] = "全部资源库"
            st.rerun()
        elif not picked_hot and st.session_state.get("_last_res_hot_pill"):
            st.session_state["_last_res_hot_pill"] = None
            st.session_state["pending_res_kw"] = ""
            st.session_state["pending_res_scope"] = st.session_state.pop("_prev_res_scope_before_hot", "当前学科")
            st.session_state.pop("last_search_pack", None)
            st.rerun()

        f0, f1, f2, f3, f4 = st.columns(5, gap="small")
        with f0:
            scope_filter = st.selectbox(
                "浏览范围",
                options=["当前学科", "全部资源库"],
                key="res_scope_filter",
                persist_state="session",
            )
        with f1:
            source_filter = st.selectbox(
                "来源筛选",
                options=["全部", "github", "gitee", "curated", "local_note"],
                format_func=format_source_cn_zyh,
                key="res_src_filter",
                persist_state="session",
            )
        with f2:
            diff_filter = st.selectbox(
                "难度筛选",
                options=["全部", "beginner", "intermediate", "advanced"],
                format_func=format_difficulty_filter_zyh,
                key="res_diff_filter",
                persist_state="session",
            )
        with f3:
            status_filter = st.selectbox(
                "学习状态",
                options=["全部", "todo", "learning", "done"],
                format_func=format_resource_status_cn_zyh,
                key="res_st_filter",
                persist_state="session",
            )
        with f4:
            sort_mode = st.selectbox(
                "排序方式",
                options=["智能相关度", "质量分最高", "星标最多", "难度由浅入深"],
                key="res_sort_mode",
                persist_state="session",
            )
        auto_attach = st.checkbox(
            f"联网搜索结果自动归入《{subject}》（默认关闭，避免无关仓库混入学科推荐；可在满意的卡片上单独点「归入」）",
            value=False,
            on_change="ignore",
            key=f"res_auto_attach_{subject}",
        )

    base_items = load_resources_zyh(subject="") if scope_filter == "全部资源库" else resources
    active_items = base_items
    mode_msg = (
        f"当前浏览{'全部学科与历史缓存' if scope_filter == '全部资源库' else f'《{subject}》专属'}资源；"
        "输入关键词回车或点击「聚合搜索」可实时抓取 GitHub 与 Gitee。"
        if db_connected
        else "当前处于离线演示模式。"
    )
    src_mode_tag = "cache"

    kw_clean = kw.strip()
    cached_pack = st.session_state.get("last_search_pack")
    from_search_pack = False
    search_target_subject = subject if auto_attach else ""
    if trigger_live:
        if not kw_clean:
            st.warning("请先输入计算机学习关键词再点击「聚合搜索」。", icon=":material/warning:")
        else:
            with st.spinner(f"正在从 GitHub、Gitee 与本地缓存聚合检索「{kw_clean}」..."):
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
        if diff_filter and diff_filter != "全部" and r.get("difficulty") != diff_filter:
            continue
        if status_filter and status_filter != "全部" and r.get("status") != status_filter:
            continue
        if terms and not from_search_pack:
            text_blob = f"{r.get('title', '')} {r.get('description', '')} {' '.join(r.get('tags', []))}".lower()
            if not all(term in text_blob for term in terms):
                continue
        shown.append(r)

    shown = sort_resources_list_zyh(shown, str(sort_mode or "智能相关度"), keyword=kw_clean)

    with st.container(horizontal=True, vertical_alignment="center"):
        mode_color = "green" if src_mode_tag == "live" else "blue"
        st.badge(
            "多源实时" if src_mode_tag == "live" else "本地缓存库",
            icon=":material/bolt:" if src_mode_tag == "live" else ":material/inventory_2:",
            color=mode_color,
        )
        st.caption(f"{mode_msg} · 共匹配 **{len(shown)}** 条（排序：{sort_mode}）")

    if not shown:
        st.warning("当前筛选条件下暂无匹配资源，可切换「全部资源库」或清空筛选条件重试。", icon=":material/search_off:")
        return

    if "readme_guides" not in st.session_state:
        st.session_state["readme_guides"] = {}

    page_size = 8
    total_pages = max(1, math.ceil(len(shown) / page_size))
    page_num = 1
    if total_pages > 1:
        with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
            st.caption(f"第 1~{total_pages} 页 · 每页展示 {page_size} 条以保持极致流畅")
            page_num = st.pagination(
                total_pages,
                default=1,
                key=f"res_pagination_{subject}_{scope_filter}_{source_filter}_{diff_filter}_{status_filter}_{sort_mode}_{kw_clean}",
            )
    start_idx = (page_num - 1) * page_size
    page_items = shown[start_idx : start_idx + page_size]

    with st.grid(2, gap="medium"):
        for offset, item in enumerate(page_items):
            render_resource_card_fragment_zyh(subject, item, start_idx + offset, db_connected)


def render_resources_page_zyh(
    subject: str, resources: list[dict[str, Any]], db_connected: bool = False
) -> None:
    """渲染多源计算机学习资源检索、双栏卡片网格、侧边抽屉导入与 AI 导读页面。"""
    render_page_header_zyh(
        title=f"多源学习资源库 · {subject}",
        subtitle="支持任意技术关键词聚合检索、一键归入学科、学习笔记管理与 AI 中文导读",
        icon=":material/explore:",
        badges=[
            ("GitHub + Gitee 多源实时", ":material/hub:", "violet"),
            ("笔记实时保存" if db_connected else "离线演示", ":material/bookmark:", "green" if db_connected else "orange"),
        ],
    )
    render_resources_browser_fragment_zyh(subject, resources, db_connected)
