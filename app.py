"""
app.py
------
Streamlit dashboard for ProcessWatch.

Layout
  Sidebar  : refresh controls + Process Lab buttons
  Main     : metrics → new detections → live process list
             → zombie snapshot → orphan snapshot → detection history (SQLite)
"""

import time
import pandas as pd
import streamlit as st

from monitor      import get_all_processes, get_system_stats
from detector     import ProcessDetector
from database     import initialize_db, save_detection, get_detections, clear_detections
from process_lab  import spawn_normal, spawn_zombie, spawn_orphan


# ── Page config & one-time setup ────────────────────────────────────────────
st.set_page_config(page_title='ProcessWatch', page_icon='🖥️', layout='wide')
initialize_db()

if 'detector' not in st.session_state:
    st.session_state.detector = ProcessDetector()
if 'lab_pids' not in st.session_state:
    st.session_state.lab_pids = []
if 'lab_procs' not in st.session_state:
    st.session_state.lab_procs = []


# Reap any finished Process Lab parent handles so they don't linger as zombies
still_running = []
for proc in st.session_state.lab_procs:
    if proc.poll() is None:
        still_running.append(proc)
st.session_state.lab_procs = still_running


# ── Title ────────────────────────────────────────────────────────────────────
st.title('🖥️ ProcessWatch')
st.caption('Orphan & Zombie Process Detection and Monitoring System')


# ── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.header('⚙️ Control Panel')

    refresh_seconds = st.slider('Refresh interval (seconds)', 2, 10, 3)
    auto_refresh    = st.checkbox('Auto-refresh', value=True)

    st.divider()
    st.subheader('🧪 Process Laboratory')
    st.caption('Spawn test processes to demonstrate lifecycle events.')

    if st.button('▶ Spawn Normal Process'):
        p = spawn_normal()
        st.session_state.lab_pids.append(p.pid)
        st.session_state.lab_procs.append(p)
        st.success(f'Normal process started — PID {p.pid}')

    if st.button('🧟 Generate Zombie'):
        try:
            p = spawn_zombie()
            st.session_state.lab_pids.append(p.pid)
            st.session_state.lab_procs.append(p)
            st.success(f'Zombie parent started — PID {p.pid}  (child exits immediately → zombie ~18 s)')
        except Exception as exc:
            st.error(str(exc))

    if st.button('👻 Generate Orphan'):
        try:
            p = spawn_orphan()
            st.session_state.lab_pids.append(p.pid)
            st.session_state.lab_procs.append(p)
            st.success(f'Orphan parent started — PID {p.pid}  (parent exits in ~5 s)')
        except Exception as exc:
            st.error(str(exc))

    st.divider()
    if st.button('🗑️ Clear Detection History'):
        clear_detections()
        st.session_state.detector.detection_history.clear()
        st.session_state.detector.seen_event_keys.clear()
        st.session_state.detector.active_orphans.clear()
        st.success('Detection history cleared.')

    if st.session_state.lab_pids:
        st.divider()
        st.caption(f"Lab PIDs this session: {st.session_state.lab_pids}")


# ── Collect data for this refresh cycle ─────────────────────────────────────
processes  = get_all_processes()
stats      = get_system_stats()
new_events = st.session_state.detector.scan(processes)

for event in new_events:
    save_detection(event)

zombies = [p for p in processes if p['status'] == 'zombie']
orphans = st.session_state.detector.get_active_orphans(processes)


# ── Metric cards ─────────────────────────────────────────────────────────────
m1, m2, m3, m4, m5 = st.columns(5)
m1.metric('Total Processes',   stats['total_processes'])
m2.metric('CPU Usage',         f"{stats['cpu']:.1f}%")
m3.metric('Memory Usage',      f"{stats['memory']:.1f}%")
m4.metric('Zombie Processes',  len(zombies))
m5.metric('Orphan Processes',  len(orphans))


# ── New detections for this scan ─────────────────────────────────────────────
st.divider()
st.subheader('🚨 New Detection Events')

if new_events:
    for event in new_events:
        msg = f"**{event['type']}** | PID {event['pid']} | `{event['name']}` — {event['details']}"
        if event['type'] == 'ZOMBIE':
            st.error(msg)
        else:
            st.warning(msg)
else:
    st.success('✅ No new detections in this scan.')


# ── Live process table ───────────────────────────────────────────────────────
st.divider()
st.subheader('📋 Live Process List')

search = st.text_input('🔍 Filter by process name or PID', placeholder='e.g. python or 1234')
df = pd.DataFrame(processes)

if not df.empty:
    if search:
        mask = (
            df['name'].astype(str).str.contains(search, case=False, na=False)
            | df['pid'].astype(str).str.contains(search, case=False, na=False)
        )
        df = df[mask]
    st.dataframe(df, width="stretch", hide_index=True)
else:
    st.info('No process records returned.')


# ── Zombie snapshot ──────────────────────────────────────────────────────────
st.divider()
st.subheader('🧟 Zombie Process Snapshot')

if zombies:
    st.dataframe(pd.DataFrame(zombies), width="stretch", hide_index=True)
else:
    st.info('No zombie processes currently visible.')


# ── Orphan snapshot ──────────────────────────────────────────────────────────
st.divider()
st.subheader('👻 Orphan Process Snapshot')

if orphans:
    st.dataframe(pd.DataFrame(orphans), width="stretch", hide_index=True)
else:
    st.info('No orphan processes currently visible.')


# ── Detection history from SQLite ────────────────────────────────────────────
st.divider()
st.subheader('📜 Detection History (SQLite)')

history = get_detections()
if history:
    history_df = pd.DataFrame(
        history,
        columns=['Timestamp', 'Type', 'PID', 'PPID', 'Name', 'Details']
    )
    st.dataframe(history_df, width="stretch", hide_index=True)
else:
    st.info('No events stored yet.')


# ── Auto-refresh ─────────────────────────────────────────────────────────────
if auto_refresh:
    time.sleep(refresh_seconds)
    st.rerun()
