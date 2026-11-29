# -*- coding: utf-8 -*-
"""后端核心模块包（李政维护），所有自定义函数使用 _lz 后缀。"""
from .models import Resource, KnowledgeNode, DailyTask, QuizRecord
from .fetcher import (score_resource_quality_lz, fetch_github_resources_lz,
                      search_all_resources_lz, recommend_resources_lz)
from .database import (
    init_db_lz, seed_demo_data_lz, save_resources_lz, get_resources_lz,
    update_resource_note_lz, save_knowledge_nodes_lz, get_knowledge_nodes_lz,
    save_quiz_record_lz, get_quiz_history_lz,
)
