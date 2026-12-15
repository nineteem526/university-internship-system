# Restricted preflight: never print configuration or process environment.
import os
import re
import sys
from pathlib import Path

def parse_env(text):
    values = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        match = re.fullmatch(r"(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)", line)
        if not match:
            raise ValueError("unsupported assignment")
        key, rest = match.groups()
        if key in values:
            raise ValueError("duplicate assignment")
        if rest.startswith("'"):
            end = rest.find("'", 1)
            if end < 0:
                raise ValueError("unterminated quote")
            value, tail = rest[1:end], rest[end+1:]
        elif rest.startswith('"'):
            end = rest.find('"', 1)
            if end < 0:
                raise ValueError("unterminated quote")
            value, tail = rest[1:end], rest[end+1:]
            if any(c in value for c in '$`\\'):
                raise ValueError("expansion")
        else:
            m = re.fullmatch(r"([A-Za-z0-9_./:@%+,=#!*?\[\]-]*)([ \t]+#.*)?", rest)
            if not m:
                raise ValueError("unsupported unquoted value")
            value, tail = m.group(1), m.group(2) or ""
        if tail and not re.fullmatch(r"[ \t]+#.*", tail):
            raise ValueError("unsupported suffix")
        values[key] = value
    return values


def main():
    env_file, db_name, pid_file = map(Path, sys.argv[1:])
    expected = db_name.resolve(strict=True)
    values = parse_env(env_file.read_text())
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
