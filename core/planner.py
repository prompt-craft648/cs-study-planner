"""前置依赖排序与按日学时预算进行的动态排程。"""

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
        foundations = set(weak)
        for _ in nodes:
            for name in list(foundations):
                foundations.update(dep for dep in by_name[name]['prerequisites'] if dep in by_name)
        blocked = set(weak)
        # 计算薄弱节点的全部后继，确保间接依赖也不会在补弱之前开学。
        for _ in nodes:
            for node in nodes:
                if set(node['prerequisites']) & blocked:
                    blocked.add(node['name'])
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
                    allocated = min(remaining, available)
                    values = (subject, node['id'], node['name'], stamp, task_type, allocated,
                              priority, 0, reason + f'；触发：{trigger_reason}')
                    result = connection.execute('INSERT INTO daily_tasks '
                        '(subject,node_id,node_name,plan_date,task_type,allocated_hours,priority,completed,reason) '
                        'VALUES (?,?,?,?,?,?,?,?,?)', values)
                    tasks.append(dict(zip(('subject','node_id','node_name','plan_date','task_type',
                                           'allocated_hours','priority','completed','reason'), values), id=result.lastrowid))
                    used[stamp] = used.get(stamp, 0) + allocated
                    remaining -= allocated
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


def mark_task_done_lz(task_id, completed=True, db_path=DEFAULT_DB):
    """切换任务完成状态；不存在或参数非法时返回 False。"""
    connection = None
    try:
        if not isinstance(completed, bool):
            return False
        connection = connect_lz(db_path)
        with connection:
            result = connection.execute('UPDATE daily_tasks SET completed=? WHERE id=?', (int(completed), task_id))
        return result.rowcount > 0
    except (sqlite3.Error, OSError, TypeError, ValueError):
        return False
    finally:
        if connection is not None:
            connection.close()
