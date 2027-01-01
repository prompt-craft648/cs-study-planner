"""M1 至 M5 自测，使用临时数据库，不接触实际学习记录。

2026-12-08 M5 留痕：新增索引及统计、双源并发及 Gitee Token、语义推荐、
DAG 关键路径、事务批量打卡、逾期查询及复习积压预测；保留原30条并新增12条。
两套测试通过；本轮按用户要求仅工作区修改，不提交、不推送，也不改 docs/。
活跃天数缺少实际打卡时间，使用已完成任务计划日近似；复习预测假设期间不复习。

2026-12-06 M4 留痕：增加 Gitee 公开接口与垃圾简介过滤；新增数据库
事务 CRUD、改名引用同步及版本化备份恢复；增加考试日期诊断；原18条
精选资源保持不变，新增网络与操作系统12条。模拟成功、超时和回滚场景
通过；真实 Gitee 请求 ReadTimeout，不能据此声称实时采集验收通过。
本轮按任务限定仅改 core/、种子文件及本测试，不改前端与 docs/。
"""

import ast
import json
import os
import sqlite3
import sys
import tempfile
from unittest.mock import patch, Mock
from contextlib import closing

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import (
    Resource, KnowledgeNode, DailyTask, QuizRecord, init_db_lz, seed_demo_data_lz,
    save_resources_lz, get_resources_lz, update_resource_note_lz,
    save_knowledge_nodes_lz, get_knowledge_nodes_lz,
    save_quiz_record_lz, get_quiz_history_lz,
)


def test_models_lz():
    """验证四个数据类与独立的可变默认值。"""
    for model in (Resource, KnowledgeNode, DailyTask, QuizRecord):
        assert isinstance(model().to_dict_lz(), dict)
    first, second = Resource(), Resource()
    first.tags.append('测试')
    assert second.tags == []
    copy = first.to_dict_lz()
    copy['tags'].clear()
    assert first.tags == ['测试']


def test_database_lz(db_path):
    """验证建表、种子数据、依赖完整性及重复初始化不改写学情。"""
    assert init_db_lz(db_path)
    with closing(sqlite3.connect(db_path)) as connection:
        names = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert names == {'resources', 'knowledge_nodes', 'daily_tasks', 'quiz_records'}
        for model, table in ((Resource, 'resources'), (KnowledgeNode, 'knowledge_nodes'),
                             (DailyTask, 'daily_tasks'), (QuizRecord, 'quiz_records')):
            fields = {row[1] for row in connection.execute(f'PRAGMA table_info({table})')}
            assert fields == set(model().to_dict_lz()), table
    nodes = get_knowledge_nodes_lz(db_path=db_path)
    assert len(nodes) == 21
    for subject in ('Python核心', '数据结构', 'MySQL'):
        selected = get_knowledge_nodes_lz(subject, db_path)
        assert len(selected) == 7
        names = {node['name'] for node in selected}
        assert all(set(node['prerequisites']) <= names for node in selected)
    assert len(get_resources_lz(db_path=db_path)) == 42
    for subject in ('Python核心', '数据结构', 'MySQL'):
        resources = get_resources_lz(subject=subject, db_path=db_path)
        assert len(resources) == 6
        assert any(r['difficulty'] == 'beginner' and 'guide' in r['tags'] for r in resources)
        assert any(r['difficulty'] in ('intermediate','advanced') and 'project' in r['tags'] for r in resources)
    assert len(get_quiz_history_lz(db_path=db_path)) == 9
    assert init_db_lz(db_path)
    assert all(value == 0 for value in seed_demo_data_lz(db_path).values())
    assert len(get_knowledge_nodes_lz(db_path=db_path)) == 21


def test_crud_lz(db_path):
    """验证筛选、去重更新、笔记保留、节点更新及测验关联。"""
    item = {'title': '中文测试资源', 'url': 'https://example.invalid/test', 'subject': '测试科目',
            'tags': ['入门', 'guide'], 'quality_score': 99}
    assert save_resources_lz([item], db_path) == 1
    resource = get_resources_lz('测试科目', keyword='中文', db_path=db_path)[0]
    assert resource['tags'] == ['入门', 'guide']
    assert update_resource_note_lz(resource['id'], 'learning', '中文笔记', db_path)
    assert save_resources_lz([dict(item, title='更新标题', quality_score=100)], db_path) == 1
    resource = get_resources_lz('测试科目', 'learning', '更新', db_path)[0]
    assert resource['notes'] == '中文笔记'
    assert len(get_resources_lz('测试科目', db_path=db_path)) == 1
    assert not update_resource_note_lz(resource['id'], 'invalid', '', db_path)
    assert not update_resource_note_lz(-1, 'todo', '', db_path)
    assert get_resources_lz(keyword="' OR 1=1 --", db_path=db_path) == []
    ids = save_knowledge_nodes_lz('测试科目', [{'name': '基础', 'status': 'weak', 'last_score': 0.4},
                                                    {'name': '进阶', 'prerequisites': ['基础']}], db_path)
    assert len(ids) == 2
    assert save_knowledge_nodes_lz('测试科目', [{'name': '基础', 'description': '补充说明'}], db_path) == ids[:1]
    node = get_knowledge_nodes_lz('测试科目', db_path)[0]
    assert node['status'] == 'weak' and node['last_score'] == 0.4
    details = [{'question': '中文题目', 'answer': 'A', 'correct_answer': 'B'}]
    first = save_quiz_record_lz(ids[0], 0.4, 10, 4, details, db_path)
    second = save_quiz_record_lz(ids[0], 0.8, 10, 8, [], db_path)
    assert first > 0 and second > first
    history = get_quiz_history_lz('测试科目', ids[0], db_path)
    assert [row['id'] for row in history] == [second, first]
    assert history[1]['wrong_details'] == details and history[0]['node_name'] == '基础'
    assert get_quiz_history_lz('不存在', db_path=db_path) == []
    assert all(value == 0 for value in seed_demo_data_lz(db_path).values())
    assert get_knowledge_nodes_lz('测试科目', db_path)[0]['status'] == 'weak'


def test_boundaries_lz(db_path, directory):
    """验证非法输入、损坏 JSON、无效外键及数据库路径错误的兜底。"""
    assert save_resources_lz(None, db_path) == 0
    assert save_resources_lz([{}, {'url': 'x', 'title': 'x', 'quality_score': float('nan')}], db_path) == 0
    assert save_knowledge_nodes_lz('', [], db_path) == []
    assert save_knowledge_nodes_lz('测试', [{'name': '错误', 'difficulty': 8}], db_path) == []
    node_id = get_knowledge_nodes_lz(db_path=db_path)[0]['id']
    for score, total, correct, details in ((-1, 10, 1, []), (1.1, 10, 1, []),
                                          (0.5, 0, 0, []), (0.5, 2, 3, []),
                                          (0.5, 2, 1, ['错误']), (True, 2, 1, [])):
        assert save_quiz_record_lz(node_id, score, total, correct, details, db_path) == 0
    assert save_quiz_record_lz(-123, 0.5, 2, 1, [], db_path) == 0
    assert save_quiz_record_lz(None, 0.5, 2, 1, [], db_path) == 0
    with closing(sqlite3.connect(db_path)) as connection, connection:
        connection.execute("UPDATE resources SET tags='损坏的JSON' WHERE id=1")
    assert next(row for row in get_resources_lz(db_path=db_path) if row['id'] == 1)['tags'] == []
    assert not init_db_lz(directory)
    assert get_resources_lz(db_path=directory) == []
    assert get_knowledge_nodes_lz(db_path=directory) == []
    assert get_quiz_history_lz(db_path=directory) == []
    assert save_resources_lz([], directory) == 0
    assert not update_resource_note_lz(1, 'done', '', directory)
    assert save_quiz_record_lz(1, 1.0, 1, 1, [], directory) == 0


def test_conventions_lz():
    """扫描自定义函数后缀，并确认核心模块未引入 UI 或终端输入。"""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for folder in ('core', 'tests'):
        for filename in os.listdir(os.path.join(root, folder)):
            if not filename.endswith('.py'):
                continue
            with open(os.path.join(root, folder, filename), encoding='utf-8') as stream:
                tree = ast.parse(stream.read())
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    assert node.name.endswith('_lz') or (node.name.startswith('__') and node.name.endswith('__'))
                    assert ast.get_docstring(node), node.name
                if folder == 'core' and isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                    assert node.func.id != 'input'
                if folder == 'core' and isinstance(node, (ast.Import, ast.ImportFrom)):
                    modules = [name.name for name in node.names] if isinstance(node, ast.Import) else [node.module or '']
                    assert all('streamlit' not in module for module in modules)
    with open(os.path.join(root, 'data', 'seed_resources.json'), encoding='utf-8') as stream:
        assert len(json.load(stream)) == 42


def main_lz():
    """在临时数据库运行测试，退出后自动清理全部测试数据。"""
    test_models_lz()
    test_conventions_lz()
    # 放在仓库内，兼容 Windows 沙箱对系统临时目录的访问限制。
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with tempfile.TemporaryDirectory(prefix='.m1-test-', dir=root) as directory:
        db_path = os.path.join(directory, 'nested', 'test.db')
        test_database_lz(db_path)
        test_crud_lz(db_path)
        test_boundaries_lz(db_path, directory)
        test_fetcher_lz(db_path)
        test_algorithms_lz(db_path)
        test_optimizations_lz(db_path)
        test_m4_lz(db_path)
        test_m5_lz(db_path)
        test_m6_perf_and_quality_lz(db_path)
    print('M1/M2/M3/M4/M5/M6 全量自测通过。')


def test_fetcher_lz(db_path):
    """模拟实时采集、超时、限流和坏响应，验证缓存隔离与推荐差异。"""
    from core import fetcher
    with patch.dict(os.environ, {'GITHUB_TOKEN': 'test-placeholder'}):
        assert fetcher.load_github_token_lz() == 'test-placeholder'
        assert fetcher.load_github_token_lz('explicit-placeholder') == 'explicit-placeholder'
    with patch.dict(os.environ, {'GITHUB_TOKEN': ''}), patch('builtins.open',
            return_value=__import__('io').StringIO('GITHUB_TOKEN="file-placeholder"\n')):
        assert fetcher.load_github_token_lz() == 'file-placeholder'
    assert fetcher.score_resource_quality_lz({'stars': 1000, 'title': 'Python'}, 'Python') > 0
    assert fetcher.search_all_resources_lz('', db_path=db_path)['items'] == []
    raw = {'name': 'python-guide', 'html_url': 'https://github.com/example/python-guide',
           'description': 'Python tutorial', 'stargazers_count': 100, 'topics': ['tutorial'],
           'pushed_at': '2026-11-28T00:00:00Z'}
    response = Mock()
    response.status_code = 200
    response.json.return_value = {'items': [raw, raw]}
    with patch.object(fetcher.requests, 'get', return_value=response) as request:
        result = fetcher.search_all_resources_lz('Python', db_path=db_path)
        assert result['source_mode'] == 'live'
        assert len([item for item in result['items'] if item['url'] == raw['html_url']]) == 1
        assert next(call for call in request.call_args_list if 'api.github.com' in call.args[0]).kwargs['timeout'] == 8
        assert 'User-Agent' in request.call_args.kwargs['headers']
        live_item = next(item for item in result['items'] if item['url'] == raw['html_url'])
        assert isinstance(live_item['id'], int)
        assert update_resource_note_lz(live_item['id'], 'learning', '不能被采集覆盖的笔记', db_path)
        refreshed = fetcher.search_all_resources_lz('Python', db_path=db_path)
        live_item = next(item for item in refreshed['items'] if item['url'] == raw['html_url'])
        assert live_item['status'] == 'learning' and live_item['notes'] == '不能被采集覆盖的笔记'
    assert any(item['url'] == raw['html_url'] for item in get_resources_lz(db_path=db_path))
    limited = Mock(status_code=403)
    limited.raise_for_status.side_effect = fetcher.requests.HTTPError('403')
    with patch.object(fetcher.requests, 'get', return_value=limited):
        fallback = fetcher.search_all_resources_lz('Python', db_path=db_path)
        assert fallback['source_mode'] == 'cache' and fallback['items']
        assert '限流或访问受限' in fallback['message']
    for error in (fetcher.requests.Timeout(), fetcher.requests.HTTPError('403')):
        with patch.object(fetcher.requests, 'get', side_effect=error):
            result = fetcher.search_all_resources_lz('Python', db_path=db_path)
            assert result['source_mode'] == 'cache' and result['items']
    response.json.return_value = {'items': None}
    with patch.object(fetcher.requests, 'get', return_value=response):
        assert fetcher.search_all_resources_lz('Python', db_path=db_path)['source_mode'] == 'cache'
    with patch.object(fetcher.requests, 'get', side_effect=AssertionError('离线模式不得请求网络')):
        assert fetcher.search_all_resources_lz('MySQL', prefer_live=False, db_path=db_path)['items']
    nodes = get_knowledge_nodes_lz('Python核心', db_path)
    weak = fetcher.recommend_resources_lz(nodes[1]['id'], db_path=db_path)
    advanced = fetcher.recommend_resources_lz(nodes[0]['id'], db_path=db_path)
    assert weak['strategy'] == '补弱入门推荐'
    assert advanced['strategy'] == '进阶实战推荐'
    assert weak['items'][0]['url'] != advanced['items'][0]['url']
    assert fetcher.recommend_resources_lz(-1, db_path=db_path)['items'] == []


def test_algorithms_lz(db_path):
    """验证 SM-2、低分补弱、高分加速、变更学时、日程保留与安全兜底。"""
    from core import (calc_sm2_update_lz, calc_retention_curve_lz, apply_quiz_feedback_lz,
                      topo_sort_nodes_lz, replan_dynamic_lz, generate_study_plan_lz,
                      get_study_plan_lz, mark_task_done_lz, get_due_review_nodes_lz)
    from datetime import date, timedelta
    start = date.today().isoformat()
    low = calc_sm2_update_lz(2.5, 6, 2, 0.4, start)
    assert low['status'] == 'weak' and low['interval_days'] == 1 and low['repetitions'] == 0
    first = calc_sm2_update_lz(2.5, 1, 0, 0.9, start)
    second = calc_sm2_update_lz(first['ef'], 1, 1, 0.9, start)
    assert first['interval_days'] == 1 and second['interval_days'] == 6
    assert second['status'] == 'mastered'
    assert calc_sm2_update_lz(2.5, 1, 0, -1) == {}
    assert calc_sm2_update_lz(2.5, 1.5, 0, 0.9) == {}
    assert len(topo_sort_nodes_lz([{'name': 'A', 'prerequisites': 42}])) == 1
    assert calc_sm2_update_lz(2.5, 1, 0, 1, '坏日期') == {}
    curve = calc_retention_curve_lz(2.5, 6)
    assert len(curve) == 15 and curve[0]['retention'] == 100
    assert all(left['retention'] >= right['retention'] for left, right in zip(curve, curve[1:]))
    assert calc_retention_curve_lz(2.5, 6, -1) == []
    assert get_due_review_nodes_lz('Python核心', start, db_path)
    order = topo_sort_nodes_lz([{'name': 'B', 'prerequisites': ['A']}, {'name': 'A', 'prerequisites': []}])
    assert [node['name'] for node in order] == ['A', 'B']
    assert len(topo_sort_nodes_lz([{'name': 'A', 'prerequisites': ['B']},
                                   {'name': 'B', 'prerequisites': ['A', '失踪']}])) == 2
    ids = save_knowledge_nodes_lz('算法闭环测试', [{'name': 'A'}, {'name': 'B', 'prerequisites': ['A']},
                                                       {'name': 'C', 'prerequisites': ['B']}], db_path)
    initial = generate_study_plan_lz('算法闭环测试', 2, start, db_path)
    assert initial['ok'] and [task['node_name'] for task in initial['tasks']] == ['A', 'B', 'C']
    feedback = apply_quiz_feedback_lz(ids[0], 0.4, 10, 4, [], db_path)
    assert feedback['after']['status'] == 'weak' and '补弱' in feedback['trigger_hint']
    assert get_quiz_history_lz(node_id=ids[0], db_path=db_path)
    weak_plan = replan_dynamic_lz('算法闭环测试', 1, 'quiz_low', start, db_path)
    assert weak_plan['ok']
    remedial = [task for task in weak_plan['tasks'] if task['task_type'] == 'remedial']
    assert remedial[0]['plan_date'] == (date.today() + timedelta(days=1)).isoformat()
    assert all(task['plan_date'] >= remedial[-1]['plan_date'] for task in weak_plan['tasks'] if task['node_name'] == 'B')
    for _ in range(2):
        feedback = apply_quiz_feedback_lz(ids[0], 0.9, 10, 9, [], db_path)
    assert feedback['after']['status'] == 'mastered'
    fast = replan_dynamic_lz('算法闭环测试', 2, 'quiz_high', start, db_path)
    assert fast['ok'] and not any(task['node_name'] == 'A' and task['task_type'] == 'learn' for task in fast['tasks'])
    completed_node = fast['tasks'][0]['node_id']
    task_id = fast['tasks'][0]['id']
    assert mark_task_done_lz(task_id, db_path=db_path)
    short = replan_dynamic_lz('算法闭环测试', 0.5, 'hours_changed', start, db_path)
    assert short['ok'] and all(task['allocated_hours'] <= 0.5 for task in short['tasks'])
    assert not any(task['node_id'] == completed_node and task['task_type'] == 'learn' for task in short['tasks'])
    daily = {}
    for task in short['tasks']:
        daily[task['plan_date']] = daily.get(task['plan_date'], 0) + task['allocated_hours']
        assert task['reason']
    assert all(hours <= 0.5 + 1e-8 for hours in daily.values())
    assert any(task['id'] == task_id and task['completed'] for task in get_study_plan_lz('算法闭环测试', db_path))
    before = get_study_plan_lz('算法闭环测试', db_path)
    assert not replan_dynamic_lz('算法闭环测试', -1, db_path=db_path)['ok']
    assert before == get_study_plan_lz('算法闭环测试', db_path)
    from core import planner
    with patch.object(planner, 'validate_number_lz', side_effect=[True, False]):
        failed = replan_dynamic_lz('算法闭环测试', 1, db_path=db_path)
    assert not failed['ok']
    assert before == get_study_plan_lz('算法闭环测试', db_path)
    assert not apply_quiz_feedback_lz(-1, 0.5, 2, 1, [], db_path)['after']
    assert not mark_task_done_lz(-1, db_path=db_path)
    save_knowledge_nodes_lz('前置补弱测试', [{'name': '基础'}, {'name': '薄弱', 'status': 'weak',
                                           'prerequisites': ['基础']}], db_path)
    foundation = replan_dynamic_lz('前置补弱测试', 1, start_date=start, db_path=db_path)
    assert [task['node_name'] for task in foundation['tasks']] == ['基础', '薄弱']


def test_optimizations_lz(db_path):
    """验证回填当日空闲学时、跨日薄弱依赖及可选学科归属兼容性。"""
    from core.planner import replan_dynamic_lz
    from core import fetcher
    from datetime import date, timedelta
    start = date.today().isoformat()
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    save_knowledge_nodes_lz('预算回填', [
        {'name': '薄弱前置', 'status': 'weak', 'estimated_hours': 3},
        {'name': '独立新学', 'estimated_hours': 1},
        {'name': '依赖后继', 'prerequisites': ['薄弱前置'], 'estimated_hours': 1},
        {'name': '间接后继', 'prerequisites': ['依赖后继'], 'estimated_hours': 1}], db_path)
    result = replan_dynamic_lz('预算回填', 2, start_date=start, db_path=db_path)
    assert result['ok']
    tasks = result['tasks']
    assert next(t for t in tasks if t['node_name'] == '独立新学')['plan_date'] == start
    remedial = [t for t in tasks if t['node_name'] == '薄弱前置']
    assert remedial[0]['plan_date'] == tomorrow
    finish = max(t['plan_date'] for t in remedial)
    assert all(t['plan_date'] >= finish for t in tasks if t['node_name'] == '依赖后继')
    direct_finish = max(t['plan_date'] for t in tasks if t['node_name'] == '依赖后继')
    assert all(t['plan_date'] >= direct_finish for t in tasks if t['node_name'] == '间接后继')
    totals = {}
    for task in tasks:
        totals[task['plan_date']] = totals.get(task['plan_date'], 0) + task['allocated_hours']
    assert all(hours <= 2 + 1e-8 for hours in totals.values())
    raw = {'name': 'subject-probe', 'html_url': 'https://github.com/example/subject-probe',
           'description': 'subject probe', 'stargazers_count': 10}
    response = Mock(status_code=200)
    response.json.return_value = {'items': [raw]}
    with patch.object(fetcher.requests, 'get', return_value=response):
        result = fetcher.search_all_resources_lz('subject probe', db_path=db_path, subject='Python核心')
        row = next(r for r in result['items'] if r['url'] == raw['html_url'])
        assert row['subject'] == 'Python核心' and isinstance(row['id'], int)
        assert any(r['url'] == raw['html_url'] for r in get_resources_lz('Python核心', db_path=db_path))
        raw['html_url'] += '-legacy'
        legacy = fetcher.search_all_resources_lz('legacy probe', 15, True, db_path)
        assert next(r for r in legacy['items'] if r['url'] == raw['html_url'])['subject'] == 'legacy probe'
        with patch.object(fetcher, 'DEFAULT_DB', db_path):
            direct = fetcher.fetch_github_resources_lz('subject probe', 3, '', subject='MySQL')
        assert next(r for r in direct['items'] if r['url'] == raw['html_url'])['subject'] == 'MySQL'


def test_m4_lz(db_path):
    """验证多源独立失败、垃圾过滤、事务 CRUD、备份回滚和考试日期兼容。"""
    import copy
    from core import database as db, fetcher, planner
    assert fetcher.is_spam_description_lz('推广' + '\u3000' * 12)
    assert not fetcher.is_spam_description_lz('Python 入门指南，包含函数、类与实践。')
    good = {'name': 'm4-python', 'html_url': 'https://gitee.com/example/m4-python',
            'description': 'python tutorial', 'stars_count': 30}
    response = Mock(status_code=200)
    response.json.return_value = [good, dict(good, name='spam', html_url='https://gitee.com/example/spam', description='\u3000'*20)]
    with patch.object(fetcher.requests, 'get', return_value=response) as request:
        result = fetcher.fetch_gitee_resources_lz('python', db_path=db_path, subject='Python核心')
        assert result['source_mode'] == 'live' and len(result['items']) == 1
        item = result['items'][0]
        assert item['source'] == 'gitee' and item['stars'] == 30 and isinstance(item['id'], int)
        assert request.call_args.kwargs['timeout'] == 6
    with patch.object(fetcher.requests, 'get', side_effect=fetcher.requests.Timeout()):
        assert fetcher.fetch_gitee_resources_lz('python', db_path=db_path)['items'] == []
    with patch.object(fetcher, 'fetch_live_lz', return_value={'ok':False,'source_mode':'cache','message':'github failed','items':[]}), patch.object(fetcher.requests,'get',return_value=response):
        assert fetcher.search_all_resources_lz('python',db_path=db_path)['source_mode'] == 'live'
    assert db.assign_resource_subject_lz(item['id'], 'M4资源', db_path)
    assert db.delete_resource_lz(item['id'], db_path)
    assert not db.delete_resource_lz(item['id'], db_path)
    ids = db.save_knowledge_nodes_lz('M4事务', [{'name':'A'}, {'name':'B','prerequisites':['A']}],db_path)
    assert planner.generate_study_plan_lz('M4事务',db_path=db_path)['ok']
    assert db.update_knowledge_node_lz(ids[0],'M4事务','改名A','说明',[],1,1,db_path)[0]
    nodes = db.get_knowledge_nodes_lz('M4事务',db_path)
    assert nodes[1]['prerequisites'] == ['改名A']
    assert any(t['node_name']=='改名A' for t in planner.get_study_plan_lz('M4事务',db_path))
    assert not db.update_knowledge_node_lz(ids[0],'M4事务','改名A','说明',['B'],1,1,db_path)[0]
    assert not db.update_knowledge_node_lz(ids[0],'M4事务','B','说明',[],1,1,db_path)[0]
    assert db.save_quiz_record_lz(ids[0],1,1,1,[],db_path)
    assert db.delete_knowledge_node_lz(ids[0],'M4事务',db_path)[0]
    assert db.get_knowledge_nodes_lz('M4事务',db_path)[0]['prerequisites'] == []
    assert not db.delete_knowledge_node_lz(ids[1],'M4事务',db_path)[0]
    # 前面的损坏缓存测试故意写入了非法 tags；先还原，再验证合法备份往返。
    with closing(sqlite3.connect(db_path)) as connection, connection:
        connection.execute("UPDATE resources SET tags='[]' WHERE id=1")
    backup = db.export_backup_json_lz(db_path)
    assert db.import_backup_json_lz(backup,db_path)[0]
    assert db.export_backup_json_lz(db_path)['tables'] == backup['tables']
    broken = copy.deepcopy(backup)
    broken['tables']['quiz_records'][0]['node_id'] = 999999
    assert not db.import_backup_json_lz(broken,db_path)[0]
    assert db.export_backup_json_lz(db_path)['tables'] == backup['tables']
    broken = copy.deepcopy(backup); broken['schema_version']=2
    assert not db.import_backup_json_lz(broken,db_path)[0]
    assert db.delete_subject_lz('M4事务',db_path)
    assert db.get_knowledge_nodes_lz('M4事务',db_path) == []
    db.save_knowledge_nodes_lz('M4考试',[{'name':'大任务','estimated_hours':10}],db_path)
    result=planner.replan_dynamic_lz('M4考试',2,start_date='2026-12-06',db_path=db_path,exam_date='2026-12-07')
    assert result['ok'] and any('考试截止日预警' in text for text in result['adjustments'])
    old=planner.get_study_plan_lz('M4考试',db_path)
    assert not planner.replan_dynamic_lz('M4考试',2,db_path=db_path,exam_date='bad')['ok']
    assert old == planner.get_study_plan_lz('M4考试',db_path)
    assert '考试截止日预警' in planner.generate_study_plan_lz('M4考试',2,'2026-12-06',db_path,exam_date='2026-12-07')['summary']


def test_m5_lz(db_path):
    """验证索引统计、双源并发、推荐、关键路径、批量打卡与未来复习预测。"""
    import threading
    from datetime import date, timedelta
    from core import database as db, planner, fetcher, forgetting
    with closing(db.connect_lz(db_path)) as conn:
        indexes = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='index'")}
        assert {'idx_resources_subject_score','idx_nodes_subject_status','idx_tasks_subject_date','idx_quiz_node_created'} <= indexes
        assert conn.execute('PRAGMA busy_timeout').fetchone()[0] == 5000
    overview = db.get_db_overview_lz(db_path)
    assert overview['exists'] and overview['knowledge_nodes'] == len(db.get_knowledge_nodes_lz(db_path=db_path))
    missing = os.path.join(os.path.dirname(db_path),'missing.db')
    assert not db.get_db_overview_lz(missing)['exists'] and not os.path.exists(missing)
    stats = db.get_global_study_stats_lz(db_path=db_path)
    assert stats['total_nodes'] == overview['knowledge_nodes']
    assert sum(row['node_count'] for row in stats['per_subject']) == stats['total_nodes']
    assert stats['total_mastered'] <= stats['total_nodes'] and stats['streak_days'] <= stats['active_days']
    barrier = threading.Barrier(2)
    def parallel_probe_lz(*args, **kwargs):
        """等待另一采集线程进入，若串行调用则超时使测试失败。"""
        barrier.wait(timeout=3)
        return {'ok':True,'source_mode':'live','message':'probe','items':[]}
    with patch.object(fetcher,'fetch_live_lz',side_effect=parallel_probe_lz) as github, patch.object(fetcher,'fetch_gitee_resources_lz',side_effect=parallel_probe_lz) as gitee:
        assert fetcher.search_all_resources_lz('python',db_path=db_path)['source_mode']=='live'
        assert github.call_count == gitee.call_count == 1 and not barrier.broken
    with patch.object(fetcher,'fetch_live_lz',side_effect=RuntimeError('timeout')), patch.object(fetcher,'fetch_gitee_resources_lz',return_value={'ok':True,'source_mode':'live','message':'gitee','items':[]}):
        assert fetcher.search_all_resources_lz('python',db_path=db_path)['source_mode']=='live'
    with patch.dict(os.environ,{'GITEE_TOKEN':'placeholder'}):
        assert fetcher.load_gitee_token_lz()=='placeholder'
        assert fetcher.load_gitee_token_lz('explicit')=='explicit'
    with patch.dict(os.environ,{'GITEE_TOKEN':''}), patch('builtins.open', return_value=__import__('io').StringIO('GITEE_TOKEN="file-placeholder"')):
        assert fetcher.load_gitee_token_lz()=='file-placeholder'
    assert fetcher.infer_resource_meta_lz('Python 入门教程','')[0]=='beginner'
    difficulty,tags = fetcher.infer_resource_meta_lz('高级项目源码','', ['existing'])
    assert difficulty=='advanced' and {'project','existing'} <= set(tags)
    graph=[{'name':'A','estimated_hours':1,'prerequisites':[]},{'name':'B','estimated_hours':3,'prerequisites':['A']},{'name':'C','estimated_hours':2,'prerequisites':['A']},{'name':'D','estimated_hours':1,'prerequisites':['B','C']}]
    assert planner.calc_critical_path_lz(graph)=={'total_hours':5.0,'path':['A','B','D'],'has_cycle':False}
    assert planner.calc_critical_path_lz(graph[:2])['total_hours']==4
    graph[0]['prerequisites']=['D']
    assert planner.calc_critical_path_lz(graph)['has_cycle']
    assert planner.calc_critical_path_lz(None)['path']==[]
    ids=db.save_knowledge_nodes_lz('M5任务',[{'name':'A'},{'name':'B'}],db_path)
    plan=planner.generate_study_plan_lz('M5任务',start_date='2026-01-01',db_path=db_path)
    task_ids=[t['id'] for t in plan['tasks']]
    assert planner.get_overdue_tasks_lz('M5任务','2026-01-02',db_path)
    assert planner.mark_task_done_lz(task_ids[0],db_path=db_path,promote_pending=True)
    assert db.get_knowledge_nodes_lz('M5任务',db_path)[0]['status']=='learning'
    assert planner.batch_mark_tasks_done_lz([task_ids[1],task_ids[1],None,-1,True,999999],db_path=db_path)==1
    assert all(n['status']=='learning' for n in db.get_knowledge_nodes_lz('M5任务',db_path))
    assert planner.get_overdue_tasks_lz('M5任务','2026-01-02',db_path)==[]
    forecast=forgetting.get_review_forecast_lz(days=7,db_path=db_path)
    assert len(forecast)==7 and forecast[0]['date']==date.today().isoformat()
    assert forecast[-1]['date']==(date.today()+timedelta(days=6)).isoformat()
    assert any(row['due_count'] for row in forecast)
    assert all(row['due_count']==len(row['nodes']) for row in forecast)
    assert forgetting.get_review_forecast_lz(days=31,db_path=db_path)==[]
    db.save_knowledge_nodes_lz('语义测试',[{'name':'递归基础','last_score':0.7,'status':'learning'}],db_path)
    node_id=db.get_knowledge_nodes_lz('语义测试',db_path)[0]['id']
    db.save_resources_lz([{'title':'普通资料','url':'https://example.invalid/m5-generic','subject':'语义测试','quality_score':80}, {'title':'递归基础练习','url':'https://example.invalid/m5-match','subject':'语义测试','quality_score':75}],db_path)
    ranked=fetcher.recommend_resources_lz(node_id,db_path=db_path)['items']
    assert ranked[0]['url'].endswith('m5-match')
    match=next(row for row in db.get_resources_lz('语义测试',db_path=db_path) if row['url'].endswith('m5-match'))
    # 让两个资源原始分数相同，比较已学标记前后的降权。
    db.save_resources_lz([{'url':match['url'],'quality_score':65}],db_path)
    assert fetcher.recommend_resources_lz(node_id,db_path=db_path)['items'][0]['url']==match['url']
    db.update_resource_note_lz(match['id'],'done','',db_path)
    assert fetcher.recommend_resources_lz(node_id,db_path=db_path)['items'][0]['url'].endswith('m5-generic')


def test_m6_perf_and_quality_lz(db_path):
    """验证单查库预测、单事务快照、按 URL 回查、中文分词评分、GitHub 智能推断与种子质量。"""
    from core import database as db, fetcher, forgetting, planner

    # 1. 验证复习积压预测消除 N+1：预测 14 天仅查询 1 次知识点表。
    with patch.object(forgetting, 'get_knowledge_nodes_lz', wraps=forgetting.get_knowledge_nodes_lz) as spy_nodes:
        fc14 = forgetting.get_review_forecast_lz(days=14, db_path=db_path)
        assert len(fc14) == 14 and spy_nodes.call_count == 1

    # 2. 验证全科统计复用同一事务快照，不二次打开数据库调用 get_due_review_nodes_lz。
    with patch.object(forgetting, 'get_due_review_nodes_lz', side_effect=AssertionError('应使用事务内快照')):
        snap = db.get_global_study_stats_lz(db_path=db_path)
        assert snap['total_nodes'] >= 21 and any(row['due_count'] > 0 for row in snap['per_subject'])

    # 3. 验证按 URL 精准回查、标签关键词检索与测验历史附带学科字段。
    seed_rows = db.get_resources_lz(db_path=db_path)
    by_url = db.get_resources_by_urls_lz([seed_rows[0]['url'], 'https://not-exists.invalid'], db_path=db_path)
    assert list(by_url) == [seed_rows[0]['url']]
    assert db.get_resources_by_urls_lz([], db_path=db_path) == {}
    assert db.get_resources_lz(keyword='Transformer', db_path=db_path)
    hist = db.get_quiz_history_lz(db_path=db_path)
    assert hist and all(row.get('subject') for row in hist)

    # 4. 验证中英文分词评分与 GitHub 采集智能难度推断。
    zh_score = fetcher.score_resource_quality_lz(
        {'title': '动态规划经典背包题解', 'description': '系统讲解动态规划与状态转移', 'stars': 100},
        '动态规划算法',
    )
    assert zh_score > 15
    adv_raw = {
        'name': 'kernel-lab',
        'full_name': 'demo/kernel-lab',
        'html_url': 'https://github.com/demo/kernel-lab',
        'description': '高级操作系统内核源码实战项目',
        'stargazers_count': 200,
        'topics': ['os'],
        'pushed_at': '2026-12-01T00:00:00Z',
    }
    resp = Mock(status_code=200)
    resp.json.return_value = {'items': [adv_raw]}
    with patch.object(fetcher.requests, 'get', return_value=resp):
        live = fetcher.fetch_live_lz('操作系统内核', 5, '', db_path, subject='操作系统')
        assert live['source_mode'] == 'live'
        adv_item = next(item for item in live['items'] if item['url'] == adv_raw['html_url'])
        assert adv_item['difficulty'] == 'advanced' and {'os', 'project', 'practice'} <= set(adv_item['tags'])

    # 5. 验证种子缓存浅拷贝隔离与 42 条种子无模板化简介。
    first_seed = fetcher.load_seed_resources_lz()
    first_seed[0]['title'] = '已污染标题'
    second_seed = fetcher.load_seed_resources_lz()
    assert len(second_seed) == 42 and second_seed[0]['title'] != '已污染标题'
    assert all('用于系统学习与动手练习' not in row['description'] for row in second_seed)

    # 6. 验证关键路径浮点舍入消除 IEEE-754 尾数误差。
    fp_graph = [
        {'name': 'N1', 'estimated_hours': 0.1, 'prerequisites': []},
        {'name': 'N2', 'estimated_hours': 0.2, 'prerequisites': ['N1']},
    ]
    assert planner.calc_critical_path_lz(fp_graph)['total_hours'] == 0.3


if __name__ == '__main__':
    main_lz()
