"""
detector.py
-----------
Detection engine:
  - Zombie   : process whose status == 'zombie'
  - Orphan   : process whose PPID changed and old parent is gone (or exited)
  - Parent changed: PPID changed but old parent still alive (reparenting)

Keeps a previous snapshot to compare against each new scan,
and tracks currently alive orphan processes.
"""

import psutil


class ProcessDetector:
    def __init__(self):
        # {pid: process_dict} from the last scan
        self.previous_processes = {}
        # all events ever found (in-memory list)
        self.detection_history = []
        # deduplicate: don't fire the same event twice
        self.seen_event_keys = set()
        # {pid: created_time} for currently alive orphan processes
        self.active_orphans = {}


    def scan(self, processes):
        """
        Compare a new process snapshot to the previous one.
        Returns a list of new detection event dicts.
        """
        current = {p['pid']: p for p in processes}
        detected = []

        # Prune active orphans that have exited (or whose PID was reused)
        self.active_orphans = {
            pid: created
            for pid, created in self.active_orphans.items()
            if pid in current and current[pid].get('created') == created
        }

        # ── 1. Zombie detection ──────────────────────────────────────────────
        for proc in processes:
            if proc['status'] == psutil.STATUS_ZOMBIE:
                key = ('ZOMBIE', proc['pid'], proc.get('created'))
                if key not in self.seen_event_keys:
                    event = {
                        'type':    'ZOMBIE',
                        'pid':     proc['pid'],
                        'ppid':    proc['ppid'],
                        'name':    proc['name'],
                        'details': 'Process has exited but parent has not called wait() yet.',
                    }
                    detected.append(event)
                    self.seen_event_keys.add(key)

        # ── 2. Parent-change / Orphan detection ──────────────────────────────
        for pid, proc in current.items():
            old = self.previous_processes.get(pid)
            if old is None:
                continue  # first time we see this process

            # Guard against PID reuse by comparing creation timestamps
            if old.get('created') != proc.get('created'):
                continue

            old_ppid = old.get('ppid')
            new_ppid = proc.get('ppid')
            if old_ppid == new_ppid:
                continue  # nothing changed

            # Is the old parent still alive (not gone and not a zombie)?
            old_parent = current.get(old_ppid)
            old_parent_alive = (
                old_parent is not None
                and old_parent.get('status') != psutil.STATUS_ZOMBIE
            )

            if not old_parent_alive:
                event_type = 'POTENTIAL ORPHAN / REPARENTING'
                details = (
                    f'Old parent (PID {old_ppid}) exited. '
                    f'PPID changed from {old_ppid} → {new_ppid}. '
                    'Process was reparented to init/subreaper.'
                )
                self.active_orphans[pid] = proc.get('created')
            else:
                event_type = 'PARENT_CHANGED'
                details = f'PPID changed from {old_ppid} → {new_ppid} (parent still alive).'

            key = (event_type, pid, proc.get('created'), old_ppid, new_ppid)
            if key not in self.seen_event_keys:
                detected.append({
                    'type':    event_type,
                    'pid':     pid,
                    'ppid':    new_ppid,
                    'name':    proc['name'],
                    'details': details,
                })
                self.seen_event_keys.add(key)

        # Save snapshot for next scan
        self.previous_processes = current
        self.detection_history.extend(detected)
        return detected


    def get_active_orphans(self, processes):
        """Return process dicts from `processes` that are currently tracked as orphans."""
        return [
            p for p in processes
            if p['pid'] in self.active_orphans
            and self.active_orphans[p['pid']] == p.get('created')
        ]


    def get_history(self):
        return list(self.detection_history)
