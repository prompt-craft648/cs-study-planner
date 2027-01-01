# -*- coding: utf-8 -*-
"""后端核心模块包，提供数据库、资源采集、SM-2 遗忘模型与拓扑排程能力。"""
from .models import Resource, KnowledgeNode, DailyTask, QuizRecord
from .fetcher import (score_resource_quality_lz, fetch_github_resources_lz,
                      search_all_resources_lz, recommend_resources_lz)
from .database import (
    init_db_lz, seed_demo_data_lz, save_resources_lz, get_resources_lz,
    update_resource_note_lz, save_knowledge_nodes_lz, get_knowledge_nodes_lz,
    save_quiz_record_lz, get_quiz_history_lz,
)

from .forgetting import (calc_sm2_update_lz, apply_quiz_feedback_lz,
                         calc_retention_curve_lz, get_due_review_nodes_lz)
from .planner import (topo_sort_nodes_lz, generate_study_plan_lz, replan_dynamic_lz,
                      get_study_plan_lz, mark_task_done_lz)

from .fetcher import fetch_gitee_resources_lz, is_spam_description_lz
from .database import (
    assign_resource_subject_lz, delete_resource_lz, delete_subject_lz,
    has_prereq_cycle_lz, update_knowledge_node_lz, delete_knowledge_node_lz,
    export_backup_json_lz, import_backup_json_lz,
)

from .database import get_db_overview_lz, get_global_study_stats_lz, get_resources_by_urls_lz
from .fetcher import (
    extract_search_tokens_lz,
    infer_resource_meta_lz,
    load_env_token_lz,
    load_gitee_token_lz,
    load_seed_resources_lz,
)
from .planner import calc_critical_path_lz, batch_mark_tasks_done_lz, get_overdue_tasks_lz
from .forgetting import compute_node_retention_lz, get_review_forecast_lz
