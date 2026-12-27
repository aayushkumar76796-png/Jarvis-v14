"""🔒 Idle auto-lock: lock the screen after N idle minutes (per user, default off). Passcode brings it back."""
import json
import os
import time

import streamlit as st

from data_paths import path as _dp

_SEC_FILE = _dp("security.json")


def get_autolock(user):
    """Idle minutes before the screen locks (0 = never). Default from JARVIS_AUTOLOCK_MIN (default 0)."""
    try:
        return int(json.load(open(_SEC_FILE, encoding="utf-8")).get("autolock", {}).get(user, os.environ.get("JARVIS_AUTOLOCK_MIN", 0)))
    except Exception:
        return int(os.environ.get("JARVIS_AUTOLOCK_MIN", 0) or 0)


def set_autolock(user, minutes):
    try:
        d = json.load(open(_SEC_FILE, encoding="utf-8"))
    except Exception:
        d = {}
    d.setdefault("autolock", {})[user] = int(minutes)
    json.dump(d, open(_SEC_FILE, "w", encoding="utf-8"))


def auto_lock_check(minutes=5):
    """Call once per page run after login. 'Idle' = no page activity."""
    if not st.session_state.get("authenticated") or st.session_state.get("locked"):
        return
    now = time.time()
    last = st.session_state.get("last_active", now)
    st.session_state.last_active = now
    if minutes and now - last > minutes * 60:
        st.session_state.locked = True
        st.rerun()
