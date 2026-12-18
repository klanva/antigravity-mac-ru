"""Локальный журнал RU.2. Записываются только заранее определённые поля."""
import datetime
import errno
import os
import platform
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

folder = Path.home() / "Library" / "Logs" / "Antigravity-Mac-RU"
path = None
def event(message):
    global path
    stamp = datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")
    print("  " + message, flush=True)
    if path:
        try:
            with open(path, "a", encoding="utf-8") as out:
                out.write(stamp + "  " + message + "\n")
        except OSError:
            path = None
            print("Запись журнала прервана. Проверьте свободное место и права.")

def start():
    global path
    try:
        folder.mkdir(parents=True, mode=0o700, exist_ok=True)
        fd, path = tempfile.mkstemp(prefix=datetime.datetime.now().strftime("RU-%Y%m%d-%H%M%S-"),suffix=".log",dir=str(folder))
        os.close(fd)
    except OSError:
        path = None
        print("Не удалось создать журнал. Результаты доступны только в окне.")
    event("Antigravity Mac RU 1.1.0-ru.2")
    event("Система {} {} • {} • Python {}".format(platform.system(),platform.mac_ver()[0],platform.machine(),platform.python_version()))
    for tool in ("codesign", "xcode-select"):
        event(tool + (" доступен" if shutil.which(tool) else " не найден"))
    location()

def location():
    if path:
        print("Журнал  ~/Library/Logs/Antigravity-Mac-RU/" + os.path.basename(path))

def reveal():
    if path and platform.system()=="Darwin":
        try:
            if subprocess.run(["/usr/bin/open","-R",path],check=False).returncode:
                location()
        except OSError:
            location()
    else:
        location()

def failure(exc):
    reasons = {errno.EACCES:"отказано в доступе",errno.EPERM:"операция запрещена",errno.ENOSPC:"недостаточно места",errno.EROFS:"том только для чтения",errno.ENOENT:"файл не найден"}
    code = getattr(exc,"errno",None)
    kind = type(exc).__name__
    event("Ошибка • " + kind + " • " + reasons.get(code, "проверьте подробности в окне терминала"))
    print("Подробности только на этом компьютере:", exc)

def signature(app):
    try:
        p = subprocess.run(["/usr/bin/codesign","--verify","--strict",app],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=40)
        result = "проверка пройдена" if p.returncode==0 else "проверка не пройдена (код %d)" % p.returncode
        event("Подпись приложения • " + result)
    except (OSError,subprocess.TimeoutExpired) as exc:
        event("Проверка подписи недоступна • " + type(exc).__name__)

def summary(app, version, binary):
    event("Antigravity 2.0 • версия " + (version if re.fullmatch(r"[0-9.]{1,30}",version) else "не определена"))
    event("Размер language_server • %d байт" % os.path.getsize(binary))
    event("Копия .agybak • " + ("есть" if os.path.isfile(binary+".agybak") else "нет"))
    signature(app)

def connectivity():
    print("Проверка обращается к Google без входа. Учитывается маршрут curl, который может отличаться от маршрута приложения.")
    if input("Выполнить HTTPS-запрос? [д/Н] ").strip().lower() not in ("д","да","y"):
        event("Запрос к Google отменён.")
        return
    p = subprocess.run(["/usr/bin/curl","-q","--silent","--output","/dev/null","--write-out","%{http_code}","--connect-timeout","5","--max-time","12","https://daily-cloudcode-pa.googleapis.com/"],capture_output=True,timeout=15)
    code = p.stdout.decode("ascii",errors="ignore")
    code = code if re.fullmatch("[0-9]{3}",code) else "000"
    reason = {5:"DNS прокси",6:"DNS сервера",7:"нет соединения",28:"тайм-аут",35:"ошибка TLS",60:"сертификат не проверен"}.get(p.returncode,"ошибка запроса")
    if p.returncode==0 and code!="000":
        reason="ответ получен, доступ к модели не проверен" if code!="407" else "прокси требует входа"
    event("Google API • HTTP %s • curl %d • %s" % (code,p.returncode,reason))
