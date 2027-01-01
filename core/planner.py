"""前置依赖排序与按日学时预算进行的动态排程。"""

from collections import deque
import sqlite3
from datetime import timedelta

from .database import DEFAULT_DB, connect_lz, get_knowledge_nodes_lz, validate_number_lz
from .forgetting import parse_today_lz, get_due_review_nodes_lz


def topo_sort_nodes_lz(nodes):
    """稳定的 Kahn 排序；缺失引用忽略，环内节点按原顺序放到末尾。"""
    if not isinstance(nodes, list):
        return []
    valid = [item for item in nodes if isinstance(item, dict) and isinstance(item.get('name'), str)]
    by_name = {item['name']: item for item in valid}
    dependencies = {name: {dep for dep in (item.get('prerequisites') if isinstance(item.get('prerequisites'), list) else [])
                           if isinstance(dep, str) and dep in by_name}
                    for name, item in by_name.items()}
    ordered = []
    remaining = list(by_name)
    while remaining:
        ready = [name for name in remaining if not dependencies[name]]
        if not ready:
            ordered.extend(by_name[name] for name in remaining)
            break
        for name in ready:
            ordered.append(by_name[name])
            remaining.remove(name)
        for name in remaining:
            dependencies[name].difference_update(ready)
    return ordered


def build_plan_lz(subject, daily_hours, start_date, db_path, trigger_reason, exam_date=''):
    """事务替换未完成任务，保留已完成任务及其当日已占学时。"""
    connection = None
    try:
        if not isinstance(subject, str) or not subject.strip() or not validate_number_lz(daily_hours, 0.01, 24):
            return {'ok': False, 'adjustments': ['学科或每日学时无效（范围 0.01~24）'], 'tasks': []}
        start = parse_today_lz(start_date)
        deadline = parse_today_lz(exam_date) if exam_date else None
        if deadline is not None and deadline < start:
            return {'ok': False, 'adjustments': ['考试日期早于开始日期'], 'tasks': []}
        nodes = topo_sort_nodes_lz(get_knowledge_nodes_lz(subject, db_path))
        if not nodes:
            return {'ok': False, 'adjustments': ['该学科没有知识点'], 'tasks': []}
        due = get_due_review_nodes_lz(subject, start.isoformat(), db_path)
        by_name = {node['name']: node for node in nodes}
        weak = {node['name'] for node in nodes if node['status'] == 'weak'}
        # 使用 O(V+E) BFS 计算薄弱节点的全部祖先（前置基础）与全部后继（受阻节点）。
        foundations = set(weak)
        ancestor_queue = deque(weak)
        while ancestor_queue:
            current_name = ancestor_queue.popleft()
            for dep in by_name[current_name]['prerequisites']:
                if dep in by_name and dep not in foundations:
                    foundations.add(dep)
                    ancestor_queue.append(dep)
        children = {name: [] for name in by_name}
        for node in nodes:
            for dep in node['prerequisites']:
                if dep in children:
                    children[dep].append(node['name'])
        blocked = set(weak)
        descendant_queue = deque(weak)
        while descendant_queue:
            current_name = descendant_queue.popleft()
            for child in children.get(current_name, ()):
                if child not in blocked:
                    blocked.add(child)
                    descendant_queue.append(child)
        jobs = []
        for node in due:
            if node['name'] not in weak:
                jobs.append((node, 'review', min(0.5, node['estimated_hours']), 1, start,
                             '遗忘复习优先：到期或记忆保留率低于70%'))
        for node in nodes:
            if node['name'] in foundations - weak and node['status'] != 'mastered':
                jobs.append((node, 'learn', node['estimated_hours'], 1, start,
                             '补弱前先巩固未掌握的前置基础'))
            if node['name'] in weak:
                jobs.append((node, 'remedial', node['estimated_hours'], 1, start + timedelta(days=1),
                             '卡壳补弱：次日优先巩固薄弱基础'))
        for node in nodes:
            if node['status'] not in ('mastered', 'weak') and node['name'] not in foundations:
                jobs.append((node, 'learn', node['estimated_hours'], 2, start,
                             '前置补弱后顺延学习' if node['name'] in blocked else '按前置依赖顺序学习'))
        adjustments = [f'重排原因：{trigger_reason}', f'每日可用学时：{daily_hours:g}']
        mastered = sum(node['status'] == 'mastered' for node in nodes)
        if mastered:
            adjustments.append(f'学霸加速：跳过 {mastered} 个已掌握节点的新学任务')
        if weak:
            adjustments.append(f'卡壳补弱：{len(weak)} 个薄弱节点插入次日补弱，依赖节点顺延')
        if due:
            adjustments.append(f'优先保障 {len(due)} 个到期或高危遗忘节点')
        connection = connect_lz(db_path)
        tasks = []
        with connection:
            used = {}
            for row in connection.execute('SELECT plan_date, SUM(allocated_hours) AS hours FROM daily_tasks '
                                          'WHERE subject=? AND completed=1 GROUP BY plan_date', (subject,)):
                used[row['plan_date']] = row['hours']
            completed_hours = {row['node_id']: row['hours'] for row in connection.execute(
                "SELECT node_id, SUM(allocated_hours) AS hours FROM daily_tasks "
                "WHERE subject=? AND completed=1 AND task_type='learn' GROUP BY node_id", (subject,))}
            connection.execute('DELETE FROM daily_tasks WHERE subject=? AND completed=0', (subject,))
            finish = {}
            cursor_date = start
            for node, task_type, hours, priority, earliest, reason in jobs:
                if not validate_number_lz(hours, 0.001, 10000):
                    raise ValueError('节点预计学时无效')
                cursor_date = earliest
                # 同名节点的复习和补弱也有先后约束；依赖完成后才开始新学。
                if task_type in ('learn', 'remedial'):
                    for prerequisite in node['prerequisites']:
                        if prerequisite in finish:
                            cursor_date = max(cursor_date, finish[prerequisite])
                # 仅新学任务扣除已完成学时，复习和新测验触发的补弱仍需重新安排。
                remaining = max(0, hours - completed_hours.get(node['id'], 0)) if task_type == 'learn' else hours
                while remaining > 1e-8:
                    stamp = cursor_date.isoformat()
                    available = max(0, daily_hours - used.get(stamp, 0))
                    if available < 1e-8:
                        cursor_date += timedelta(days=1)
                        continue
                    allocated = round(min(remaining, available), 4)
                    values = (subject, node['id'], node['name'], stamp, task_type, allocated,
                              priority, 0, reason + f'；触发：{trigger_reason}')
                    result = connection.execute(
                        'INSERT INTO daily_tasks '
                        '(subject,node_id,node_name,plan_date,task_type,allocated_hours,priority,completed,reason) '
                        'VALUES (?,?,?,?,?,?,?,?,?)',
                        values,
                    )
                    tasks.append(dict(
                        zip(
                            ('subject', 'node_id', 'node_name', 'plan_date', 'task_type',
                             'allocated_hours', 'priority', 'completed', 'reason'),
                            values,
                        ),
                        id=result.lastrowid,
                    ))
                    used[stamp] = round(used.get(stamp, 0) + allocated, 4)
                    remaining = round(remaining - allocated, 4)
                finish[node['name']] = cursor_date
        if deadline is not None and tasks:
            last = max(parse_today_lz(task['plan_date']) for task in tasks)
            if last > deadline:
                days = (deadline - start).days + 1
                total_hours = sum(task['allocated_hours'] for task in tasks) + sum(hours for stamp, hours in used.items() if start.isoformat() <= stamp <= deadline.isoformat()) - sum(task['allocated_hours'] for task in tasks if task['plan_date'] <= deadline.isoformat())
                suggested = max(daily_hours, total_hours / days)
                adjustments.append(f'考试截止日预警：当前排程超出目标日 {(last-deadline).days} 天，建议每日学时至少 {suggested:.2f}h（预算估算，仍受前置依赖和次日补弱约束）')
        return {'ok': True, 'adjustments': adjustments, 'tasks': tasks}
    except (sqlite3.Error, OSError, TypeError, ValueError, OverflowError):
        return {'ok': False, 'adjustments': ['重排失败，原有日程已保留'], 'tasks': []}
    finally:
        if connection is not None:
            connection.close()


def generate_study_plan_lz(subject, daily_hours=2.0, start_date='', db_path=DEFAULT_DB, exam_date=''):
    """按复习、补弱和拓扑新学顺序生成日程。"""
    result = build_plan_lz(subject, daily_hours, start_date, db_path, 'initial', exam_date=exam_date)
    return {'ok': result['ok'], 'summary': '；'.join(result['adjustments']), 'tasks': result['tasks']}


def replan_dynamic_lz(subject, daily_hours, trigger_reason='manual', start_date='', db_path=DEFAULT_DB, exam_date=''):
    """根据最新学情与每日学时重排，返回可展示的调整原因。"""
    return build_plan_lz(subject, daily_hours, start_date, db_path, trigger_reason, exam_date=exam_date)


def get_study_plan_lz(subject, db_path=DEFAULT_DB):
    """按日期和优先级返回指定学科任务。"""
    connection = None
    try:
        connection = connect_lz(db_path)
        return [dict(row) for row in connection.execute('SELECT * FROM daily_tasks WHERE subject=? '
                                                       'ORDER BY plan_date,priority,id', (subject,))]
    except (sqlite3.Error, OSError, TypeError, ValueError):
        return []
    finally:
        if connection is not None:
            connection.close()


def mark_task_done_lz(task_id, completed=True, db_path=DEFAULT_DB, promote_pending=False):
    """单任务事务打卡；可选联动推进未开始知识点。"""
    return batch_mark_tasks_done_lz([task_id], completed, db_path, promote_pending) > 0


def batch_mark_tasks_done_lz(task_ids, completed=True, db_path=DEFAULT_DB, promote_pending=True):
    """单事务批量更新有效任务 ID，忽略重复、不存在及非法 ID。"""
    connection = None
    try:
        if not isinstance(task_ids, (list, tuple, set)) or type(completed) is not bool or type(promote_pending) is not bool:
            return 0
        ids = {value for value in task_ids if type(value) is int and value > 0}
        if not ids:
            return 0
        connection = connect_lz(db_path)
        count = 0
        with connection:
            connection.execute('BEGIN IMMEDIATE')
            for task_id in ids:
                count += connection.execute(
                    'UPDATE daily_tasks SET completed=? WHERE id=?',
                    (int(completed), task_id),
                ).rowcount
                if completed and promote_pending:
                    connection.execute(
                        "UPDATE knowledge_nodes SET status='learning' "
                        "WHERE status='pending' AND id=(SELECT node_id FROM daily_tasks WHERE id=?)",
                        (task_id,),
                    )
        return count
    except (sqlite3.Error, OSError, TypeError, ValueError):
        return 0
    finally:
        if connection is not None:
            connection.close()


def get_overdue_tasks_lz(subject='', today='', db_path=DEFAULT_DB):
    """查询未完成且计划日期早于指定日的任务，按日期优先级排序。"""
    connection = None
    try:
        stamp = parse_today_lz(today).isoformat()
        connection = connect_lz(db_path)
        query = 'SELECT * FROM daily_tasks WHERE completed=0 AND plan_date<?'
        args = [stamp]
        if subject:
            query += ' AND subject=?'
            args.append(subject)
        return [
            dict(row)
            for row in connection.execute(query + ' ORDER BY plan_date, priority, id', args)
        ]
    except (sqlite3.Error, OSError, TypeError, ValueError):
        return []
    finally:
        if connection is not None:
            connection.close()


def calc_critical_path_lz(nodes):
    """以 Kahn 拓扑序和动态规划求 DAG 最长累计学时路径；不是单人总学时预算。"""
    empty = {'total_hours': 0.0, 'path': [], 'has_cycle': False}
    if not isinstance(nodes, list) or not nodes:
        return empty
    graph = {}
    for node in nodes:
        if (
            not isinstance(node, dict)
            or not isinstance(node.get('name'), str)
            or not node['name'].strip()
            or node['name'] in graph
            or not validate_number_lz(node.get('estimated_hours'), 0)
            or not isinstance(node.get('prerequisites', []), list)
            or not all(isinstance(dep, str) for dep in node.get('prerequisites', []))
        ):
            return empty
        graph[node['name']] = node
    if any(dep not in graph for node in nodes for dep in node.get('prerequisites', [])):
        return empty
    pending = {name: set(node.get('prerequisites', [])) for name, node in graph.items()}
    best, paths = {}, {}
    while pending:
        ready = [name for name, deps in pending.items() if not deps]
        if not ready:
            return dict(empty, has_cycle=True)
        for name in ready:
            deps = graph[name].get('prerequisites', [])
            parent = max(deps, key=best.get) if deps else None
            best[name] = graph[name]['estimated_hours'] + (best[parent] if parent else 0)
            paths[name] = (paths[parent] if parent else []) + [name]
            del pending[name]
        for deps in pending.values():
            deps.difference_update(ready)
    end = max(best, key=best.get)
    return {
        'total_hours': round(float(best[end]), 2),
        'path': paths[end],
        'has_cycle': False,
    }
