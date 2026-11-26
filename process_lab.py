"""
process_lab.py
--------------
Creates short-lived test processes for demonstration purposes.
All processes exit on their own — nothing is killed externally.

Three experiments:
  spawn_normal()  – child sleeps ~12 s then exits
  spawn_zombie()  – parent forks, child exits immediately, parent waits 18 s
                    before reaping → child is a zombie for ~18 s
  spawn_orphan()  – parent exits after 3 s; child keeps running for 25 s
                    → child becomes an orphan (reparented to init)
"""

import os
import subprocess
import sys


def spawn_normal():
    """Start a child process that sleeps briefly and then exits normally."""
    code = "import time; time.sleep(12)"
    proc = subprocess.Popen([sys.executable, '-c', code])
    return proc


def spawn_zombie():
    """
    Unix only.
    Parent forks a child, child exits immediately (os._exit), parent delays
    calling waitpid() so the child lingers as a zombie for ~18 seconds.
    """
    if os.name != 'posix':
        raise RuntimeError('Zombie demo requires a Unix/Linux OS.')

    code = r'''
import os, time
child_pid = os.fork()
if child_pid == 0:
    # Child: exit right away without cleanup → becomes zombie
    os._exit(0)
else:
    # Parent: intentionally delay reaping so child stays zombie
    print(f"[ZombieDemo] parent PID={os.getpid()}  child PID={child_pid}", flush=True)
    time.sleep(18)          # child is a zombie during this sleep
    os.waitpid(child_pid, 0)  # now reap the zombie
    print("[ZombieDemo] child reaped, zombie cleaned up.", flush=True)
'''
    proc = subprocess.Popen([sys.executable, '-c', code])
    return proc


def spawn_orphan():
    """
    Unix only.
    Parent forks a child, waits 5 s so the monitor can record the original
    parent-child link, then exits while the child keeps running for 25 s.
    The OS reparents the child to init / subreaper.
    """
    if os.name != 'posix':
        raise RuntimeError('Orphan demo requires a Unix/Linux OS.')

    code = r'''
import os, time
child_pid = os.fork()
if child_pid == 0:
    # Child: keep running after parent exits
    print(f"[OrphanDemo] child PID={os.getpid()} started", flush=True)
    time.sleep(25)
    print("[OrphanDemo] child exiting.", flush=True)
    os._exit(0)
else:
    # Parent: give the monitor a scan cycle to record the parent-child relation,
    # then exit so the child becomes an orphan.
    print(f"[OrphanDemo] parent PID={os.getpid()}  child PID={child_pid}", flush=True)
    time.sleep(5)
    print("[OrphanDemo] parent exiting — child will be orphaned.", flush=True)
    os._exit(0)
'''
    proc = subprocess.Popen([sys.executable, '-c', code])
    return proc
