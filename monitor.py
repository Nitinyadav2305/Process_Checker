"""
monitor.py
----------
Reads all visible processes and basic system stats using psutil.
Returns plain Python dicts — no extra logic here.
"""

import psutil


def get_all_processes():
    """Return a snapshot of accessible processes and basic attributes."""
    processes = []

    for proc in psutil.process_iter(
        ['pid', 'ppid', 'name', 'status', 'create_time', 'memory_info']
    ):
        try:
            info = proc.info
            memory = info.get('memory_info')
            memory_mb = round(memory.rss / (1024 * 1024), 2) if memory else 0.0

            processes.append({
                'pid':       info.get('pid'),
                'ppid':      info.get('ppid'),
                'name':      info.get('name') or 'Unknown',
                'status':    info.get('status') or 'unknown',
                'created':   info.get('create_time'),
                'memory_mb': memory_mb,
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue

    return processes


def get_system_stats():
    """Return basic system CPU, memory, and process-count metrics."""
    return {
        'cpu':             psutil.cpu_percent(interval=0.1),
        'memory':          psutil.virtual_memory().percent,
        'total_processes': len(psutil.pids()),
    }
