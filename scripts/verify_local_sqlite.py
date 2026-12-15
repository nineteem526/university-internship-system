# Restricted preflight: never print configuration or process environment.
import os
import re
import sys
from pathlib import Path

def main():
    env_file, db_name, pid_file = map(Path, sys.argv[1:])
    expected = db_name.resolve(strict=True)
    # Only simple assignments are accepted; no shell evaluation, expansion or escapes.
    values = {}
    for raw in env_file.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        m = re.fullmatch(r'(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(?:\x27([^\x27]*)\x27|\x22([^\x22]*)\x22|([^\s#]*))', line)
        if not m:
            return False
        key = m.group(1)
        val = next((v for v in m.groups()[1:] if v is not None), '')
        if any(c in val for c in '$`\\;&|()<>{}!*?~'):
            return False
        if key in values:
            return False
        values[key] = val
    if values.get('DATABASE_URL', '').strip():
        return False
    if values.get('DB_PATH') and Path(values['DB_PATH']).resolve() != expected:
        return False
    if os.environ.get('DATABASE_URL', '').strip():
        return False
    if os.environ.get('DB_PATH') and Path(os.environ['DB_PATH']).resolve() != expected:
        return False
    pid = int(pid_file.read_text().strip())
    proc = Path('/proc') / str(pid)
    cmd = (proc/'cmdline').read_bytes().replace(b'\x00', b' ')
    if b'uvicorn' not in cmd or b'app.main:app' not in cmd:
        return False
    entries = (proc/'environ').read_bytes().split(b'\x00')
    process_env = dict(x.split(b'=', 1) for x in entries if b'=' in x)
    if process_env.get(b'DATABASE_URL', b'').strip():
        return False
    if Path(os.fsdecode(process_env.get(b'DB_PATH', b''))).resolve() != expected:
        return False
    st = expected.stat()
    for fd in (proc/'fd').iterdir():
        try:
            f = fd.stat()
            if (f.st_dev, f.st_ino) == (st.st_dev, st.st_ino):
                return True
        except OSError:
            continue
    return False

try:
    sys.exit(0 if main() else 1)
except (OSError, ValueError, IndexError):
    sys.exit(1)
