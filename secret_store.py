"""Save API keys ONCE - Jarvis remembers them after every restart/sleep.

  * Keys are encrypted (crypto_utils / JARVIS_ENCRYPTION_KEY) and written to jarvis_data/api_keys.enc.
  * Cloud sync (private GitHub repo) already backs up all of jarvis_data/, so the file comes back on a wiped host.
    Saving a key triggers an immediate upload - you never wait for the 5 minute timer.
  * load_into_environ() puts saved keys into os.environ, so the rest of Jarvis keeps using os.environ.get("GROQ_API_KEY").
  * A key saved here wins over a Streamlit Secret with the same name (so changing a key in the app really changes it).
    Remove it here to fall back to the Secret.

ONE-TIME bootstrap (these must stay in Streamlit Secrets because they are needed BEFORE any data can be restored):
    GITHUB_SYNC_TOKEN, GITHUB_SYNC_REPO, JARVIS_ENCRYPTION_KEY
"""
import json
import os
import re
import time

import streamlit as st

from data_paths import path as _dp

try:
    from crypto_utils import decrypt_text, encrypt_text, encryption_active
except Exception:
    encrypt_text = decrypt_text = None

    def encryption_active():
        return False

FILE = _dp("api_keys.enc")
HISTORY = _dp("api_keys_history.enc")
BACKUP = _dp("api_keys.backup.json")
NAME_RE = re.compile(r"^[A-Z][A-Z0-9_]{2,60}$")
# These three are needed BEFORE any saved data can be restored, so they can only live in Streamlit Secrets (or .env on your own PC).
BOOTSTRAP = {"GITHUB_SYNC_TOKEN", "GITHUB_SYNC_REPO", "JARVIS_ENCRYPTION_KEY"}
try:
    from env_utils import KNOWN_KEYS
    SUGGESTED = [k for k, _d in KNOWN_KEYS if k not in BOOTSTRAP]
except Exception:
    SUGGESTED = ["GROQ_API_KEY", "ELEVENLABS_API_KEY", "ELEVENLABS_VOICE_ID", "OPENAI_API_KEY", "CUSTOM_LLM_API_KEY", "JARVIS_ADMIN_PASSCODE"]


def _read():
    if not os.path.exists(FILE) or not decrypt_text:
        return {}
    try:
        return json.loads(decrypt_text(open(FILE, encoding="utf-8").read()))
    except Exception:
        return {}


def _write(d):
    if not encrypt_text or not encryption_active():
        raise RuntimeError("Encryption is not active (pip install cryptography) - refusing to store keys as plain text.")
    tmp = FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(encrypt_text(json.dumps(d)))
    os.replace(tmp, FILE)                                 # atomic: a crash can never leave a half-written file


def load_into_environ():
    """Call once at start-up (after cloud_sync.restore_if_empty()). Returns the names loaded."""
    keys = _read()
    for k, v in keys.items():
        if v:
            os.environ[k] = v
    return sorted(keys)


def names():
    return sorted(_read())


def save_key(name, value, sync=True):
    """-> (ok, message)"""
    name, value = (name or "").strip().upper(), (value or "").strip()
    if not NAME_RE.match(name):
        return False, "Name must be CAPITAL_LETTERS_AND_UNDERSCORES, e.g. GROQ_API_KEY."
    if name in BOOTSTRAP:
        return False, f"{name} must be set in Streamlit Secrets (it is needed before saved data can be restored)."
    if not value:
        return False, "Enter a value first."
    try:
        d = _read()
        if d.get(name) and d[name] != value:
            _remember_old(name, d[name], "replaced")
        d[name] = value
        _write(d)
    except Exception as e:
        return False, str(e)
    os.environ[name] = value
    return True, "Saved. " + (_push_now() if sync else "")


def delete_key(name, sync=True):
    d = _read()
    _remember_old(name, d.pop(name, None) or "", "deleted")          # soft delete: the value stays recoverable in the history
    _write(d)
    return "Removed. " + (_push_now() if sync else "")


def _push_now():
    try:
        import cloud_sync
        if not cloud_sync.configured():
            return "(Cloud sync is not set up, so this only survives while the server's disk does.)"
        ok, msg = cloud_sync.push()
        return "Backed up to your private repo ✅" if ok else f"Cloud backup failed: {msg}"
    except Exception as e:
        return f"Cloud backup failed: {str(e)[:80]}"


def _mask(v):
    return v[:4] + "••••••" + v[-4:] if len(v) > 10 else "••••••"


def render_api_key_manager(can_edit=True):
    """Control Panel block: add / replace / remove keys. Values are never shown in full."""
    st.markdown("#### 🔑 API keys (saved once, kept forever)")
    if not encrypt_text or not encryption_active():
        st.error("Encryption is not active (pip install cryptography) - keys cannot be saved safely.")
        return
    if not os.environ.get("JARVIS_ENCRYPTION_KEY"):
        st.warning("Add JARVIS_ENCRYPTION_KEY to your Streamlit Secrets first (My Data → Cloud sync → Generate a key). "
                   "Without it a host restart can make saved keys unreadable.")
    saved = _read()
    if saved:
        for k, v in saved.items():
            a, b = st.columns([5, 1])
            a.code(f"{k} = {_mask(v)}", language=None)
            if can_edit and b.button("🗑", key=f"ssdel_{k}", help=f"Remove {k}"):
                st.toast(delete_key(k))
                st.rerun()
    else:
        st.caption("Nothing saved yet - add your key below once.")
    if not can_edit:
        return
    with st.form("ss_form", clear_on_submit=True):
        pick = st.selectbox("Which key", SUGGESTED + ["Other…"])
        other = st.text_input("Custom name", placeholder="MY_SERVICE_API_KEY") if pick == "Other…" else ""
        val = st.text_input("Value", type="password")
        if st.form_submit_button("💾 Save key", type="primary"):
            ok, msg = save_key(other if pick == "Other…" else pick, val)
            if ok:
                st.toast(msg)
                st.rerun()
            st.error(msg)



# ----------------------------------------------------------------- never lose a key: history, backup file, recovery
def _hist():
    try:
        return json.loads(decrypt_text(open(HISTORY, encoding="utf-8").read())) if os.path.exists(HISTORY) else []
    except Exception:
        return []


def _remember_old(name, value, why):
    if not value or not encrypt_text:
        return
    h = [r for r in _hist() if not (r["name"] == name and r["value"] == value)]
    h.insert(0, {"name": name, "value": value, "why": why, "at": time.strftime("%Y-%m-%d %H:%M")})
    seen, keep = {}, []
    for r in h:                                                  # last 5 old values per key
        seen[r["name"]] = seen.get(r["name"], 0) + 1
        if seen[r["name"]] <= 5:
            keep.append(r)
    with open(HISTORY, "w", encoding="utf-8") as f:
        f.write(encrypt_text(json.dumps(keep)))


def history():
    return _hist()


def restore_old(index):
    h = _hist()
    if 0 <= index < len(h):
        return save_key(h[index]["name"], h[index]["value"], sync=True)
    return False, "Not found."


def _kdf(passphrase, salt):
    import base64, hashlib
    return base64.urlsafe_b64encode(hashlib.scrypt(passphrase.encode("utf-8"), salt=salt, n=2 ** 14, r=8, p=1, dklen=32))


def make_backup(passphrase):
    """-> JSON text of ALL keys, locked with YOUR passphrase (not tied to any server key). Keep this file anywhere (Drive, phone, email)."""
    import base64, os as _os
    from cryptography.fernet import Fernet
    if len(passphrase or "") < 8:
        raise ValueError("Use a passphrase of at least 8 characters.")
    salt = _os.urandom(16)
    token = Fernet(_kdf(passphrase, salt)).encrypt(json.dumps(_read()).encode("utf-8"))
    doc = json.dumps({"app": "jarvis-keys", "v": 1, "kdf": "scrypt", "salt": base64.b64encode(salt).decode(), "data": token.decode(), "names": sorted(_read())}, indent=1)
    with open(BACKUP, "w", encoding="utf-8") as f:
        f.write(doc)
    return doc


def restore_backup(passphrase, text):
    """-> (ok, message). Merges the backup into the saved keys (nothing is deleted)."""
    import base64
    from cryptography.fernet import Fernet, InvalidToken
    try:
        d = json.loads(text)
        keys = json.loads(Fernet(_kdf(passphrase, base64.b64decode(d["salt"]))).decrypt(d["data"].encode()).decode())
    except (InvalidToken, ValueError, KeyError):
        return False, "Wrong passphrase or not a Jarvis key backup file."
    cur = _read()
    for k, v in keys.items():
        if cur.get(k) != v:
            _remember_old(k, cur.get(k, ""), "replaced by backup restore")
        os.environ[k] = v
    cur.update(keys)
    _write(cur)
    return True, f"Restored {len(keys)} key(s). " + _push_now()


def sources():
    """Where each key comes from right now."""
    saved = _read()
    out = {}
    for k in sorted(set(saved) | {n for n in SUGGESTED if os.environ.get(n)}):
        out[k] = "saved vault" + (" + environment" if os.environ.get(k) else "") if k in saved else "Secrets / .env only (NOT in the vault - add it here so it can never be lost)"
    return out


def render_key_safety(can_edit=True):
    """Extra block under the key list: where keys live, backup file, history / undo."""
    import streamlit as st
    st.markdown("##### 🛟 Keep your keys safe forever")
    st.caption("Keys live in `jarvis_data/api_keys.enc` (encrypted, included in your GitHub backup). Deleting or replacing a key keeps the old value in "
               "History below, so nothing is ever lost by accident.")
    for name, src in sources().items():
        st.caption(f"• **{name}** - {src}")
    if not can_edit:
        return
    with st.expander("⬇️ Make a backup file with your own passphrase (do this once, keep the file safe)"):
        pw = st.text_input("Passphrase (8+ characters - write it down!)", type="password", key="ks_pw")
        if st.button("Create backup file", key="ks_make") and pw:
            try:
                doc = make_backup(pw)
                st.download_button("⬇️ Download jarvis_keys_backup.json", doc.encode("utf-8"), "jarvis_keys_backup.json", "application/json", key="ks_dl")
                st.success("Created. It is locked with your passphrase and also saved in your private GitHub vault.")
            except Exception as e:
                st.error(str(e))
        up = st.file_uploader("Restore keys from a backup file", type=["json"], key="ks_up")
        pw2 = st.text_input("Passphrase of that file", type="password", key="ks_pw2")
        if up is not None and pw2 and st.button("Restore keys", key="ks_restore"):
            ok, msg = restore_backup(pw2, up.getvalue().decode("utf-8", "ignore"))
            (st.success if ok else st.error)(msg)
    h = history()
    if h:
        with st.expander(f"↩️ History - {len(h)} old / deleted value(s) you can bring back"):
            for i, r in enumerate(h):
                a, b = st.columns([5, 1])
                a.caption(f"{r['name']} = {_mask(r['value'])} · {r['why']} · {r['at']}")
                if b.button("↩️", key=f"ks_undo_{i}", help="Bring this value back"):
                    ok, msg = restore_old(i)
                    st.toast(msg)
                    st.rerun()
