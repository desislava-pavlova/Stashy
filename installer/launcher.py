"""The installed program's starting point: find the data folders, bring
every stash up to date, serve Stashy, and show a small window with Open
and Quit in place of a console.

Data never lives in the program's folder. The stashes are in "Stashy
data", beside it; the secret key, the log and the settings of this
computer are in %LOCALAPPDATA%\\Stashy. STASHY_HOME, STASHY_APPDATA and
STASHY_PORT override the three, which is how the checks stay away from
real data.
"""

import ctypes
import hashlib
import os
import secrets
import socket
import sys
import threading
import time
import tkinter
import urllib.request
import webbrowser
from ctypes import wintypes
from pathlib import Path
from tkinter import messagebox, simpledialog

import window


HOST, DEFAULT_PORT = "127.0.0.1", 8000


def home_folder():
    """Beside the program's folder, so an update, or deleting the
    program, leaves it alone."""
    beside = Path(sys.executable).parent.parent / "Stashy data"
    return Path(os.environ.get("STASHY_HOME") or beside)


def only_instance(app_data):
    """A handle to keep while this copy runs, or None if another is
    already starting or running with the same data."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.restype = wintypes.HANDLE
    name = "Local\\Stashy-" + hashlib.sha256(str(app_data).lower().encode()).hexdigest()
    handle = kernel.CreateMutexW(None, False, name)
    return None if ctypes.get_last_error() == 183 else handle  # 183: it already exists


def wait_for(app_data):
    """The port the other copy answered on within two minutes, else
    None. It is read each time: that copy may still be choosing."""
    for _ in range(240):
        port = chosen_port(app_data)
        if is_stashy(port):
            return port
        time.sleep(0.5)
    return None


def reset_pin(app_data):
    """`Stashy.exe --reset-pin`: the last resort when the PIN and the
    recovery code are both lost. Like manage.py reset_pin, it needs no
    proof beyond access to the files."""
    prepare_environment(app_data)
    import django

    django.setup()
    from django.core.exceptions import ValidationError

    from finance.stashes import StashError, registry

    root = tkinter.Tk()
    root.withdraw()
    name = simpledialog.askstring("Reset a PIN", "Whose stash?", parent=root)
    pin = name and simpledialog.askstring("Reset a PIN", "New 4-digit PIN:", show="*", parent=root)
    if not pin:
        return
    try:
        _, owner = registry.reset_pin_directly(name, pin)
    except (StashError, ValidationError) as error:
        messagebox.showerror("Reset a PIN", " ".join(getattr(error, "messages", [str(error)])))
    else:
        messagebox.showinfo("Reset a PIN", f"The PIN of {owner}'s stash was changed.")


def app_data_folder():
    return Path(os.environ.get("STASHY_APPDATA") or Path(os.environ["LOCALAPPDATA"]) / "Stashy")


def chosen_port(app_data):
    """STASHY_PORT, else the number in port.txt, else 8000."""
    saved = app_data / "port.txt"
    text = os.environ.get("STASHY_PORT") or (
        saved.read_text(encoding="utf-8") if saved.exists() else ""
    )
    return int(text) if text.strip().isdigit() else DEFAULT_PORT


def address_of(port):
    return f"http://stashy.localhost:{port}/"


def is_free(port):
    """Whether no other program answers on `port` and it can be taken.
    Both of this computer's own addresses are asked, because a browser
    may try either for stashy.localhost."""
    for family, address in ((socket.AF_INET, HOST), (socket.AF_INET6, "::1")):
        with socket.socket(family) as sock:
            sock.settimeout(0.5)
            if sock.connect_ex((address, port)) == 0:
                return False
    with socket.socket() as sock:
        try:
            sock.bind((HOST, port))
        except OSError:
            return False
    return True


def free_port(app_data):
    """The saved port, or the next free one after it. It is saved, so
    the address stays the same from one start to the next."""
    first = chosen_port(app_data)
    for port in range(first, min(first + 100, 65536)):
        if is_free(port):
            (app_data / "port.txt").write_text(str(port), encoding="utf-8")
            return port
    raise RuntimeError(f"No free port from {first} upwards on this computer.")


def secret_key(app_data):
    """Made on the first launch and kept, so logins outlive restarts."""
    key_file = app_data / "secret_key.txt"
    if not key_file.exists():
        key_file.write_text(secrets.token_urlsafe(50), encoding="utf-8")
    return key_file.read_text(encoding="utf-8").strip()


def prepare_environment(app_data):
    # A program with no console has no output streams.
    if sys.stdout is None or sys.stderr is None:
        log = open(app_data / "program.log", "a", encoding="utf-8", buffering=1)  # noqa: SIM115
        sys.stdout = sys.stderr = log
    os.environ.update(
        STASHY_HOME=str(home_folder()),
        STASHY_APPDATA=str(app_data),
        STASHY_PROGRAM_DIR=str(Path(sys.executable).parent),
        STASHY_PACKED=sys._MEIPASS,
        SECRET_KEY=secret_key(app_data),
        DEBUG="False",
        ALLOWED_HOSTS="localhost,127.0.0.1",
        DJANGO_SETTINGS_MODULE="stashy.settings.program",
    )


def prepare_databases():
    """What Stashy.bat does at each launch, through the same steps."""
    import django

    django.setup()
    from django.conf import settings
    from django.core.management import call_command

    from finance.stashes import registry, upkeep

    def say(message):
        print(message)

    def is_pending(name):
        registry.ensure_registered(name)
        try:
            call_command("migrate", database=name, check_unapplied=True, verbosity=0)
        except SystemExit:
            return True
        return False

    def migrate(name):
        call_command("migrate", database=name, interactive=False, verbosity=0)

    settings.STASHES_DIR.mkdir(parents=True, exist_ok=True)
    call_command("migrate", interactive=False, verbosity=0)
    upkeep.upgrade_stashes(settings.STASHES_DIR, is_pending=is_pending, migrate=migrate, say=say)
    upkeep.quarterly_backups(settings.STASHES_DIR, say=say)


def is_stashy(port):
    try:
        with urllib.request.urlopen(f"http://{HOST}:{port}/", timeout=5) as response:
            return b"Stashy" in response.read()
    except OSError:
        return False


def start_server(port):
    from waitress.server import create_server

    from stashy.wsgi import application

    server = create_server(application, host=HOST, port=port, threads=8, ident="Stashy")
    threading.Thread(target=server.run, daemon=True).start()


def show_window(app_data, address):
    picture = Path(sys._MEIPASS) / "staticfiles" / "finance" / "img" / "mascot-face-192.png"
    control = window.build(
        picture, lambda: webbrowser.open(address), app_data / "window_theme.txt"
    )
    control.after(300, lambda: webbrowser.open(address))
    control.mainloop()


def main():
    app_data = app_data_folder()
    app_data.mkdir(parents=True, exist_ok=True)
    if "--reset-pin" in sys.argv:
        reset_pin(app_data)
        return
    try:
        running = only_instance(app_data)
        if running is None:
            port = wait_for(app_data)
            if port is None:
                raise RuntimeError("Stashy is already starting, but it hasn't answered.")
            webbrowser.open(address_of(port))
            return
        port = free_port(app_data)
        address = address_of(port)
        prepare_environment(app_data)
        prepare_databases()
        start_server(port)
    except Exception as error:
        import traceback

        traceback.print_exc()
        messagebox.showerror("Stashy couldn't start", f"{error}\n\nDetails: {app_data}")
        return
    if "--no-window" in sys.argv:
        threading.Event().wait()
    show_window(app_data, address)


if __name__ == "__main__":
    main()
