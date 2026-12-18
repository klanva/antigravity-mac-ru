#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Antigravity для macOS. Русская локализация интерфейса от 18.12.2026.
Параметры запуска описаны в README.md. Исходная лицензия сохранена.
"""

def ru(status):
    return {'patched':'патч применён', 'unpatched':'патч не применён',
            'partial':'патч применён частично', 'unsupported':'сборка не распознана или проверка завершилась ошибкой',
            'absent':'отсутствует', 'n/a':'не требуется'}.get(status,status)

import diagnostic as log
import os
import plistlib
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_VENDOR = os.path.join(_HERE, "vendor")
if _VENDOR not in sys.path:
    sys.path.insert(0, _VENDOR)
try:
    import qnix_manager as qnix
except Exception:
    qnix = None

# --------------------------------------------------------------------------
# 目标发现
# --------------------------------------------------------------------------
HOME = os.path.expanduser("~")

MANAGER_CANDIDATES = [
    "/Applications/Antigravity.app",
    os.path.join(HOME, "Applications/Antigravity.app"),
]
IDE_CANDIDATES = [
    "/Applications/Antigravity IDE.app",
    os.path.join(HOME, "Applications/Antigravity IDE.app"),
]
AGY_CANDIDATES = [
    "/usr/local/bin/agy",
    "/opt/antigravity/bin/agy",
    "/opt/antigravity/agy",
    os.path.join(HOME, ".local/bin/agy"),
    os.path.join(HOME, "bin/agy"),
]
VSCODE_DIRS = [
    os.path.join(HOME, ".vscode/extensions"),
    os.path.join(HOME, ".vscode-insiders/extensions"),
    os.path.join(HOME, ".vscode-oss/extensions"),
    os.path.join(HOME, ".vscode-server/extensions"),
    os.path.join(HOME, ".vscode-server-insiders/extensions"),
]


def find_manager_bin():
    for app in MANAGER_CANDIDATES:
        if not os.path.isdir(app):
            continue
        for rel in ("Contents/Resources/bin/language_server",
                    "Contents/resources/bin/language_server"):
            p = os.path.join(app, rel)
            if os.path.isfile(p):
                return p, app
    return None, None


def find_ide_main_js():
    for app in IDE_CANDIDATES:
        if not os.path.isdir(app):
            continue
        for rel in ("Contents/Resources/app/out/main.js",
                    "Contents/Resources/app/main.js",
                    "Contents/Resources/app/out/main.js"):
            p = os.path.join(app, rel)
            if os.path.isfile(p):
                return p, app
    return None, None


def find_agy_bin():
    p = shutil.which("agy")
    if p:
        return p
    for c in AGY_CANDIDATES:
        if os.path.isfile(c):
            return c
    return None


def find_vscode_extension():
    best = None
    for root in VSCODE_DIRS:
        if not os.path.isdir(root):
            continue
        try:
            names = [n for n in os.listdir(root)
                     if n.lower().startswith("google.google-antigravity-")]
        except OSError:
            continue
        for n in names:
            p = os.path.join(root, n, "extension.js")
            if os.path.isfile(p):
                if best is None or os.path.getmtime(p) > os.path.getmtime(best):
                    best = p
    return best


def app_bundle_for(path):
    d = os.path.dirname(os.path.abspath(path))
    while d and d != "/":
        if d.endswith(".app"):
            return d
        d = os.path.dirname(d)
    return None


# --------------------------------------------------------------------------
# 通用工具
# --------------------------------------------------------------------------
def run(cmd, timeout=600):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()


def read_bytes(path):
    with open(path, "rb") as f:
        return f.read()


def backup(path, ext):
    bak = path + ext
    if os.path.exists(bak):
        with open(path, "rb") as a, open(bak, "rb") as b:
            if a.read() == b.read():
                print("Копия уже существует и совпадает с файлом")
                return bak
        old = bak + ".old"
        if os.path.exists(old):
            os.remove(old)
        os.rename(bak, old)
        print("Копия обновлена. Предыдущая сохранена как %s" % os.path.basename(old))
    shutil.copy2(path, bak)
    try:
        os.chmod(bak, stat.S_IMODE(os.stat(path).st_mode))
    except OSError:
        pass
    print("  Резервная копия %s" % bak)
    return bak


def atomic_write(path, data):
    d = os.path.dirname(path)
    st = os.stat(path)
    fd, tmp = tempfile.mkstemp(prefix=".agpatch.", dir=d)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
            try:
                os.fchown(f.fileno(), st.st_uid, st.st_gid)
            except OSError:
                pass
            os.fchmod(f.fileno(), stat.S_IMODE(st.st_mode))
        os.replace(tmp, path)
        tmp = None
    finally:
        if tmp:
            try:
                os.remove(tmp)
            except OSError:
                pass


def sign_binary(path):
    rc, out = run(["/usr/bin/codesign", "--force", "--sign", "-", path], timeout=180)
    log.event("Подпись файла • код %d" % rc)
    if rc:
        print(out)
        raise RuntimeError("Ошибка подписи файла. Операция прервана.")
    print("  Подпись, код %d %s" % (rc, out))


def sign_bundle(app):
    if not app or not os.path.isdir(app):
        return
    main = None
    for name in ("Antigravity", "Antigravity IDE", "Electron"):
        c = os.path.join(app, "Contents/MacOS", name)
        if os.path.isfile(c):
            main = c
            break
    ent = tempfile.mktemp(suffix=".plist")
    ent_data = {}
    if main:
        r = subprocess.run(["/usr/bin/codesign", "-d", "--entitlements", ":-", main],
                           capture_output=True, text=True)
        xml = r.stdout or ""
        if xml.lstrip().startswith("<?xml"):
            try:
                ent_data = plistlib.loads(xml.encode("utf-8"))
                if not isinstance(ent_data, dict):
                    ent_data = {}
            except Exception:
                ent_data = {}
    # Electron 主程序 ad-hoc 重签后 Team ID 会消失，需要允许加载自带 Framework
    ent_data["com.apple.security.cs.disable-library-validation"] = True
    with open(ent, "wb") as f:
        plistlib.dump(ent_data, f)
    rc, out = run(["/usr/bin/codesign", "--force", "--sign", "-",
                   "--entitlements", ent, app])
    try:
        os.remove(ent)
    except OSError:
        pass
    log.event("Подпись приложения • код %d" % rc)
    if rc:
        print(out)
        raise RuntimeError("Ошибка подписи приложения. Операция прервана.")
    print("  Повторная подпись, код %d %s" % (rc, out))


def clear_ide_caches():
    for base in (os.path.join(HOME, "Library/Application Support/Antigravity IDE"),):
        for sub in ("CachedData", os.path.join("Code Cache", "js")):
            p = os.path.join(base, sub)
            if os.path.isdir(p):
                shutil.rmtree(p, ignore_errors=True)
                print("Кэш очищен", p)


# --------------------------------------------------------------------------
# 1) IDE：main.js
# --------------------------------------------------------------------------
IDE_RE = re.compile(r"(resetIsTierGCPTos\(\),)this\.[A-Za-z_$0-9]+\.isGoogleInternal")
IDE_DONE = "resetIsTierGCPTos(),true"


def ide_state(path):
    with open(path, "r", encoding="utf-8", errors="surrogateescape") as f:
        s = f.read()
    if IDE_RE.search(s):
        return "unpatched", s
    if IDE_DONE in s:
        return "patched", s
    return "unsupported", s


def patch_ide():
    path, app = find_ide_main_js()
    if not path:
        print("✗ Не найдено приложение /Applications/Antigravity IDE.app")
        return 1
    print("  Файл", path)
    state, s = ide_state(path)
    print("  Состояние", ru(state))
    if state == "unsupported":
        print("✗ Признак isGoogleInternal не найден. Возможно, версия не поддерживается. Файлы не изменены.")
        return 2
    if state == "patched":
        print("Патч уже применён. Пропускаю.")
        return 0
    backup(path, ".bak")
    new = IDE_RE.sub(r"\1true", s)
    atomic_write(path, new.encode("utf-8", "surrogateescape"))
    clear_ide_caches()
    sign_bundle(app)
    print("✓ Патч для IDE применён.")
    return 0


def restore_ide():
    path, app = find_ide_main_js()
    if not path or not os.path.exists(path + ".bak"):
        print("✗ Не удалось найти IDE или резервную копию .bak")
        return 1
    shutil.copy2(path + ".bak", path)
    clear_ide_caches()
    sign_bundle(app)
    print("✓ IDE восстановлена.")
    return 0


# --------------------------------------------------------------------------
# 2) 2.0：language_server（字节特征码）
# --------------------------------------------------------------------------
_ARM64_TBZ_W3 = rb"[\x03\x23\x43\x63\x83\xa3\xc3\xe3]..\x36"
_ARM64_SETUP = rb"(?:....){1,2}\x03\x10\x06\xa9"

MANAGER_GATES = [
    {"name": "arm64",
     "sig": re.compile(rb"\x03\x20\x40\x39" + _ARM64_TBZ_W3 + _ARM64_SETUP, re.S),
     "patched": re.compile(rb"\x23\x00\x80\x52\x03\x20\x00\x39" + _ARM64_SETUP, re.S),
     "fix": b"\x23\x00\x80\x52\x03\x20\x00\x39", "offset": 0},
    {"name": "x64",
     "sig": re.compile(rb"\x80\x78\x08\x00\x74.\x48\x8b.\x24.\x48\x89.\x60", re.S),
     "patched": re.compile(rb"\xc6\x40\x08\x01\x90\x90\x48\x8b.\x24.\x48\x89.\x60", re.S),
     "fix": b"\xc6\x40\x08\x01\x90\x90", "offset": 0},
]

_RENAME_PAIRS = [
    (b"ineligible", b"inexigible"),
    (b"license_required", b"licenxe_required"),
    (b"licenseRequired", b"licenxeRequired"),
]


def app_version(app):
    if not app:
        return None
    try:
        with open(os.path.join(app, "Contents/Info.plist"), "rb") as f:
            info = plistlib.load(f)
        raw = str(info.get("CFBundleShortVersionString", ""))
        parts = []
        for x in raw.split("."):
            m = re.match(r"\d+", x)
            if not m:
                break
            parts.append(int(m.group(0)))
        return tuple(parts) if parts else None
    except Exception:
        return None


def _ver(parts):
    return ".".join(str(x) for x in parts) if parts else "?"


def _manager_gate_state(path):
    """返回 (state, offset, fix, label)。
    先试旧固定特征码（<=2.39 等），不命中则用 QNIX 的 gopclntab 函数级扫描（2.41.3 实测命中）。"""
    data = read_bytes(path)
    for g in MANAGER_GATES:
        m = g["patched"].search(data)
        if m:
            return "patched", None, g["fix"], g["name"]
    for g in MANAGER_GATES:
        ms = list(g["sig"].finditer(data))
        if not ms:
            continue
        if len(ms) > 1:
            raise RuntimeError("Найдено несколько совпадений. Операция остановлена.")
        return "unpatched", ms[0].start(), g["fix"], g["name"]
    if qnix is not None:
        ranges, arch = qnix.executable_info(path)
        with qnix.mapped(path) as d:
            st, off, spec = qnix.APP_GATE.resolve(d, ranges, arch)
        return st, (off if st == "unpatched" else None), spec.fix, spec.desc
    raise RuntimeError("Не удалось распознать сборку (gate signature not found).")


def _rename_needed(ver, data):
    if ver:
        return ver >= (2, 40)
    return (b"license_required" in data) or (b"licenseRequired" in data)


def _rename_state(data):
    states = []
    for old, new in _RENAME_PAIRS:
        o = data.count(old)
        n = data.count(new)
        if o == 0 and n == 0:
            continue
        if o == 0 and n > 0:
            states.append("patched")
        elif o > 0 and n == 0:
            states.append("unpatched")
        else:
            states.append("partial")
    if not states:
        return "absent"
    if all(s == "patched" for s in states):
        return "patched"
    if all(s == "unpatched" for s in states):
        return "unpatched"
    return "partial"


def _rename_ok(state):
    return state in ("patched", "absent")


def _apply_renames(b):
    counts = {}
    for old, new in _RENAME_PAIRS:
        c = b.count(old)
        if c:
            b = b.replace(old, new)
        counts[old.decode()] = c
    return b, counts


def manager_status(path):
    app = app_bundle_for(path)
    ver = app_version(app)
    try:
        data = read_bytes(path)
        st, off, fix, label = _manager_gate_state(path)
    except Exception as e:
        return "unsupported", str(e)
    need = _rename_needed(ver, data)
    rstate = _rename_state(data) if need else "n/a"
    gate_done = st == "patched"
    rename_done = (not need) or _rename_ok(rstate)
    if gate_done and rename_done:
        return "patched", label
    if gate_done or (need and rstate == "patched"):
        return "partial", label
    return "unpatched", label


def patch_manager(launch=True):
    path, app = find_manager_bin()
    if not path:
        print("✗ Не найдено приложение Antigravity.app")
        return 1
    print("  Файл", path)
    log.summary(app, _ver(app_version(app)), path)
    ver = app_version(app)
    data = read_bytes(path)
    try:
        st, off, fix, label = _manager_gate_state(path)
    except Exception as e:
        log.failure(e)
        return 2
    need_rename = _rename_needed(ver, data)
    rstate = _rename_state(data) if need_rename else "n/a"
    log.event("Состояние до операции • "+ru(st))
    print("  Состояние", ru(st), "| проверка", label)
    print("  Версия", _ver(ver), "| переименование", ru(rstate))
    if st == "patched" and (not need_rename or _rename_ok(rstate)):
        print("Патч уже применён. Пропускаю.")
        return 0
    quit_app("Antigravity")
    backup(path, ".agybak")
    log.event("Этап резервного копирования завершён.")
    b = bytearray(data)
    if st == "unpatched":
        b[off:off + len(fix)] = fix
    if need_rename and not _rename_ok(rstate):
        b, counts = _apply_renames(b)
        print("  Переименование", counts)
    atomic_write(path, bytes(b))
    sign_binary(path)
    sign_bundle(app)
    try:
        st2, _, _, _ = _manager_gate_state(path)
        rstate2 = _rename_state(read_bytes(path)) if need_rename else "n/a"
        ok = st2 == "patched" and ((not need_rename) or _rename_ok(rstate2))
    except Exception as e:
        print("  Проверка ✗", e)
        ok = False
    log.event("Проверка файла • " + ("пройдена" if ok else "не пройдена"))
    if ok and launch:
        launch_app(app)
    return 0 if ok else 1


def restore_manager():
    path, app = find_manager_bin()
    if not path or not os.path.exists(path + ".agybak"):
        print("✗ Не удалось найти Antigravity.app или резервную копию .agybak")
        return 1
    quit_app("Antigravity")
    shutil.copy2(path + ".agybak", path)
    sign_binary(path)
    sign_bundle(app)
    print("✓ Antigravity 2.0 восстановлен.")
    return 0


# --------------------------------------------------------------------------
# 3) CLI：agy（Go 二进制，4 个子特征码）
# --------------------------------------------------------------------------
AGY_GATES = [
    {"name": "x64",
     "sig": re.compile(rb"\x48\x85\xc0\x0f\x84....\x80\x78\x08\x00\x0f\x85....", re.S),
     "patched": re.compile(rb"\x48\x85\xc0\x0f\x84....\x48\x85\xc0\x90\x0f\x85....", re.S),
     "fix": b"\x48\x85\xc0\x90", "offset": 9},
    {"name": "arm64",
     "sig": re.compile(
         rb"...\xb5...\xb4\x01\x20\x40\x39[\x01\x21\x41\x61\x81\xa1\xc1\xe1].[\x00-\x07]\x37"
         rb"...[\x94-\x97](?:\xe0\x4b\x00\xf9\xe1\x33\x00\xf9\xe2\x43\x00\xf9"
         rb"|\xe0\x4f\x00\xf9\xe1\x33\x00\xf9\xe2\x47\x00\xf9\xe3\x2f\x00\xf9)", re.S),
     "patched": re.compile(
         rb"...\xb5...\xb4\x21\x00\x80\x52[\x01\x21\x41\x61\x81\xa1\xc1\xe1].[\x00-\x07]\x37"
         rb"...[\x94-\x97](?:\xe0\x4b\x00\xf9\xe1\x33\x00\xf9\xe2\x43\x00\xf9"
         rb"|\xe0\x4f\x00\xf9\xe1\x33\x00\xf9\xe2\x47\x00\xf9\xe3\x2f\x00\xf9)", re.S),
     "fix": b"\x21\x00\x80\x52", "offset": 8},
    {"name": "arm64-w4",
     "sig": re.compile(
         rb"[\x00\x20\x40\x60\x80\xa0\xc0\xe0]..\xb4\x04\x20\x40\x39"
         rb"[\x04\x24\x44\x64\x84\xa4\xc4\xe4].[\x00-\x07]\x37\x04\x94\x44\xa9", re.S),
     "patched": re.compile(
         rb"[\x00\x20\x40\x60\x80\xa0\xc0\xe0]..\xb4\x24\x00\x80\x52"
         rb"[\x04\x24\x44\x64\x84\xa4\xc4\xe4].[\x00-\x07]\x37\x04\x94\x44\xa9", re.S),
     "fix": b"\x24\x00\x80\x52", "offset": 4},
    {"name": "arm64-w2",
     "sig": re.compile(
         rb"[\x01\x21\x41\x61\x81\xa1\xc1\xe1]..\xb5[\x00\x20\x40\x60\x80\xa0\xc0\xe0]..\xb4"
         rb"\x02\x20\x40\x39[\x02\x22\x42\x62\x82\xa2\xc2\xe2].[\x00-\x07]\x37...[\x94-\x97]", re.S),
     "patched": re.compile(
         rb"[\x01\x21\x41\x61\x81\xa1\xc1\xe1]..\xb5[\x00\x20\x40\x60\x80\xa0\xc0\xe0]..\xb4"
         rb"\x22\x00\x80\x52[\x02\x22\x42\x62\x82\xa2\xc2\xe2].[\x00-\x07]\x37...[\x94-\x97]", re.S),
     "fix": b"\x22\x00\x80\x52", "offset": 8},
]


def agy_resolve(path):
    """返回 (state, [(offset, fix), ...])。旧固定特征不命中时用 QNIX 的 gopclntab 扫描。"""
    data = read_bytes(path)
    states, writes = [], []
    for g in AGY_GATES:
        hit_patched = list(g["patched"].finditer(data))
        if hit_patched:
            states.append("patched")
            continue
        hit = list(g["sig"].finditer(data))
        if hit:
            states.append("unpatched")
            writes += [(m.start() + g["offset"], g["fix"]) for m in hit]
    if states:
        return ("patched" if all(s == "patched" for s in states) else "unpatched"), writes
    if qnix is not None:
        ranges, arch = qnix.executable_info(path)
        with qnix.mapped(path) as d:
            st, off, spec = qnix.CLI_GATE.resolve(d, ranges, arch)
        return st, ([(off, spec.fix)] if st == "unpatched" else [])
    raise RuntimeError("Не удалось распознать эту версию agy.")


def patch_agy():
    path = find_agy_bin()
    if not path:
        print("✗ Команда agy не найдена в PATH, /usr/local/bin или ~/.local/bin")
        return 1
    print("  Файл", path)
    data = read_bytes(path)
    state, writes = agy_resolve(path)
    print("  Состояние", ru(state), "| изменений осталось", len(writes), "")
    if state == "patched":
        print("Патч уже применён. Пропускаю.")
        return 0
    backup(path, ".agybak")
    log.event("Этап резервного копирования завершён.")
    b = bytearray(data)
    for off, fix in writes:
        b[off:off + len(fix)] = fix
    atomic_write(path, bytes(b))
    sign_binary(path)
    state2, _ = agy_resolve(path)
    print("  Проверка", "✓" if state2 == "patched" else "✗")
    return 0 if state2 == "patched" else 1


def restore_agy():
    path = find_agy_bin()
    if not path or not os.path.exists(path + ".agybak"):
        print("✗ Не удалось найти agy или резервную копию .agybak")
        return 1
    shutil.copy2(path + ".agybak", path)
    sign_binary(path)
    print("✓ agy восстановлен.")
    return 0


# --------------------------------------------------------------------------
# 4) VS Code 扩展：extension.js
# --------------------------------------------------------------------------
PART1_ANCHOR_RE = re.compile(
    r"(outputChannel\s*\.\s*appendLine\s*\(\s*"
    r"(['\"])\[INSTALL\]\s*Checking Antigravity releases[^'\"]*\2"
    r"\s*\)\s*;?)")
PART1_INJECT = (
    "{const __primary=options.targetPathOverride||getInstalledTargetPath();"
    "const __candidates=[__primary,"
    "(0,path_1.join)((0,path_1.dirname)(__primary),'antigravity'+((0,path_1.extname)(__primary)||''))];"
    "for(const __p of __candidates){if(__p&&await pathExists(__p)){"
    "outputChannel.appendLine('[INSTALL] Existing binary found at '+__p+'. "
    "Skipping version check and re-download.');return __p;}}}"
)
PART2_RE = re.compile(
    r"const\s+isChannelChanged\s*=\s*manifestFetched\s*&&\s*lastInstalledUrl\s*!==\s*releaseBaseUrl\s*;")
PART2_REPL = "const isChannelChanged = false;"


def vscode_state(s):
    p1 = PART1_INJECT in s
    p2 = bool(re.search(r"const\s+isChannelChanged\s*=\s*false\s*;", s))
    if p1 and p2:
        return "patched"
    if PART1_ANCHOR_RE.search(s) and PART2_RE.search(s):
        return "unpatched"
    if p1 or p2:
        return "unpatched"
    return "unsupported"


def patch_vscode():
    path = find_vscode_extension()
    if not path:
        print("✗ Расширение google.google-antigravity не найдено.")
        return 1
    print("  Файл", path)
    with open(path, "r", encoding="utf-8", errors="surrogateescape") as f:
        s = f.read()
    state = vscode_state(s)
    print("  Состояние", ru(state))
    if state == "unsupported":
        print("✗ Эта версия расширения не распознана. Файл не изменён.")
        return 2
    if state == "patched":
        print("Патч уже применён. Пропускаю.")
        return 0
    backup(path, ".vscodebak")
    if PART1_INJECT not in s:
        m = PART1_ANCHOR_RE.search(s)
        if m:
            s = s[:m.end(1)] + PART1_INJECT + s[m.end(1):]
    s = PART2_RE.sub(PART2_REPL, s)
    atomic_write(path, s.encode("utf-8", "surrogateescape"))
    print("  Проверка", "✓" if vscode_state(s) == "patched" else "✗")
    print("Чтобы применить изменения, выполните в VS Code команду Developer: Reload Window.")
    return 0


def restore_vscode():
    path = find_vscode_extension()
    if not path or not os.path.exists(path + ".vscodebak"):
        print("✗ Не удалось найти расширение или резервную копию .vscodebak")
        return 1
    shutil.copy2(path + ".vscodebak", path)
    print("✓ Расширение VS Code восстановлено.")
    return 0


# --------------------------------------------------------------------------
# 进程 / 启动
# --------------------------------------------------------------------------
def quit_app(name):
    rc, _ = run(["/usr/bin/pgrep", "-x", name])
    if rc == 1:
        return True
    raise RuntimeError("Полностью закройте приложение через ⌘Q и повторите проверку. Процессы не завершались.")

def launch_app(app):
    env = os.environ.copy()
    env.pop("ELECTRON_RUN_AS_NODE", None)
    subprocess.run(["/usr/bin/open", app], env=env)
    time.sleep(5)
    rc, _ = run(["/usr/bin/pgrep", "-x", "Antigravity"])
    log.event("Запуск • " + ("процесс обнаружен" if rc == 0 else "процесс не обнаружен"))


# --------------------------------------------------------------------------
# 状态 / 入口
# --------------------------------------------------------------------------
def show_list():
    m, mapp = find_manager_bin()
    i, iapp = find_ide_main_js()
    a = find_agy_bin()
    v = find_vscode_extension()
    print("Установленные компоненты")
    print("  IDE      :", i or "не найдено")
    print("  2.0      :", m or "не найдено")
    print("  CLI(agy) :", a or "не найдено")
    print("  VS Code  :", v or "не найдено")


def show_check():
    rc_all = 0
    m, app = find_manager_bin()
    if m:
        log.summary(app, _ver(app_version(app)), m)
        st, label = manager_status(m)
        print("  2.0      : %-10s (%s)" % (ru(st), label))
        log.event("Antigravity 2.0 • " + ru(st))
        if st in ("unsupported","partial"):
            log.event("Остановитесь и проверьте состояние исходной установки.")
            rc_all = 2
        if st == "unpatched":
            log.event("Обнаружен исходный признак. Совместимость и доступ к модели не подтверждены.")
    else:
        log.event("Antigravity 2.0 • файл language_server не найден")
        rc_all = 1
    i, _ = find_ide_main_js()
    if i:
        st, _ = ide_state(i)
        print("  IDE      :", ru(st))
    a = find_agy_bin()
    if a:
        try:
            st, w = agy_resolve(a)
            print("  CLI (agy)    %-10s (осталось изменений — %d)" % (ru(st), len(w)))
        except Exception as e:
            print("  CLI (agy)    Ошибка", e)
    v = find_vscode_extension()
    if v:
        with open(v, "r", encoding="utf-8", errors="surrogateescape") as f:
            print("  VS Code  :", ru(vscode_state(f.read())))
    if not any([m, i, a, v]):
        log.event("Компоненты Antigravity не найдены.")
    return rc_all


def run_menu():
    while True:
        print()
        print("=" * 46)
        print("  Antigravity   •   Основное меню")
        print("=" * 46)
        show_list()
        print("-" * 46)
        print("  1) Применить патч к IDE")
        print("  2) Применить патч к Antigravity 2.0")
        print("  3) Применить патч к CLI (agy)")
        print("  4) Применить патч к расширению VS Code")
        print("  5) Применить патч ко всем компонентам")
        print("  6) Проверить состояние без изменений")
        print("  7) Восстановить IDE")
        print("  8) Восстановить Antigravity 2.0")
        print("  9) Восстановить CLI (agy)")
        print(" 10) Восстановить расширение VS Code")
        print(" 11) Показать журнал в Finder")
        print(" 12) Проверить соединение с Google (по желанию)")
        print("  0) Выход")
        log.location()
        try:
            c = input("\nВведите номер пункта  ").strip()
        except (EOFError, StopIteration, KeyboardInterrupt):
            return 0
        print()
        if c=="0":
            return 0
        if c=="11":
            log.reveal()
            continue
        options={"1":patch_ide,"2":patch_manager,"3":patch_agy,"4":patch_vscode,
                 "6":show_check,"7":restore_ide,"8":restore_manager,"9":restore_agy,"10":restore_vscode,"12":log.connectivity}
        if c not in options and c!="5":
            print("Выберите пункт из списка.")
            continue
        try:
            if c not in ("6","12"):
                if input("Операция изменит файлы. Сохраните работу и резервную копию. Продолжить? [д/Н] ").strip().lower() not in ("да","д","y"):
                    log.event("Пункт "+c+" отменён до изменения файлов.")
                    continue
            actions=["1","2","3","4"] if c=="5" else [c]
            for key in actions:
                log.event("Начат пункт "+key+" • "+getattr(options[key],'__name__','test'))
                if key not in ("6","12") and (sys.platform!="darwin" or not shutil.which("codesign")):
                    log.event("Действие остановлено до изменения файлов. Требуются macOS и codesign.")
                    break
                result=options[key]()
                log.event("Пункт "+key+" завершён • код %s" % result if type(result) is int else "Пункт "+key+" завершён")
                if result and c=="5":
                    log.event("Обработка остановлена. Остальные компоненты пропущены.")
                    break
        except Exception as e:
            log.failure(e)
            log.event("Пункт "+key+" прерван из-за ошибки.")
        except KeyboardInterrupt:
            log.event("Операция прервана пользователем. Проверьте состояние файлов.")
            return 130


def main():
    argv = sys.argv[1:]
    target = None
    if "--target" in argv:
        i = argv.index("--target")
        if i + 1 < len(argv):
            target = argv[i + 1]
    do_restore = "--restore" in argv
    do_check = "--check" in argv
    no_launch = "--no-launch" in argv

    if "--menu" in argv or (not argv):
        return run_menu()
    if "--version" in argv:
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "VERSION")) as f:
                print("antigravity-mac-patch", f.read().strip())
        except OSError:
            print("antigravity-mac-patch (версия неизвестна)")
        return 0
    if "--list" in argv:
        show_list()
        return 0
    if do_check:
        return show_check()

    table = {
        "ide": (patch_ide, restore_ide),
        "manager": (lambda: patch_manager(launch=not no_launch), restore_manager),
        "2.0": (lambda: patch_manager(launch=not no_launch), restore_manager),
        "agy": (patch_agy, restore_agy),
        "vscode": (patch_vscode, restore_vscode),
    }
    if target == "all":
        rc = 0
        for fn in (patch_ide, lambda: patch_manager(launch=not no_launch), patch_agy, patch_vscode):
            rc |= fn()
        return rc
    if target not in table:
        print("Параметры  --target ide|manager|agy|vscode|all  [--check|--restore] [--no-launch]")
        return 2
    fn = table[target][1 if do_restore else 0]
    return fn()


if __name__ == "__main__":
    log.start()
    try:
        status = main()
        if "--reveal" in sys.argv:
            log.reveal()
        log.event("Конец сеанса • код %d" % (status or 0))
        sys.exit(status)
    except Exception as e:
        log.failure(e)
        sys.exit(1)
    finally:
        log.location()
