"""Runs the built program and uses it: first launch, a new stash, the
welcome wizard, the main pages with every file they ask for, both
exports, moving the data folder, and the installer's update over it.

Build first (installer\\build.bat), then:

    .venv\\Scripts\\python.exe installer\\checks\\check_program.py

Everything happens in a temporary folder, so your own stashes are never
touched. The program gets no PATH to Python, which is a hint but not the
proof a computer without Python would be.
"""

import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from http.cookiejar import CookieJar
from pathlib import Path


DIST = Path(__file__).resolve().parents[2] / "dist"
HOST, PORT = "127.0.0.1", 8765
BASE = f"http://{HOST}:{PORT}"
PAGES = ["/", "/accounts/", "/categories/", "/payees/", "/transactions/", "/reminders/",
         "/import/", "/reports/", "/settings/"]  # fmt: skip


class Form(HTMLParser):
    """What a browser would send for a page's first form that has a CSRF
    token, with nothing changed."""

    def __init__(self, html):
        super().__init__()
        self.fields, self.done = [], False
        self.select = self.chosen = self.first = self.textarea = None
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if self.done:
            return
        name, kind = attrs.get("name"), attrs.get("type", "text")
        if tag == "input" and name and kind not in ("submit", "button", "file"):
            if kind not in ("checkbox", "radio") or "checked" in attrs:
                self.fields.append((name, attrs.get("value", "on" if kind == "checkbox" else "")))
        elif tag == "select":
            self.select, self.chosen, self.first = name, [], None
        elif tag == "option" and self.select:
            value = attrs.get("value", "")
            self.first = value if self.first is None else self.first
            if "selected" in attrs:
                self.chosen.append(value)
        elif tag == "textarea":
            self.textarea = name

    def handle_data(self, data):
        if self.textarea and not self.done:
            self.fields.append((self.textarea, data))

    def handle_endtag(self, tag):
        if tag == "textarea":
            self.textarea = None
        elif tag == "select" and self.select:
            values = self.chosen or [self.first or ""]
            self.fields += [(self.select, value) for value in values]
            self.select = None
        elif tag == "form" and any(n == "csrfmiddlewaretoken" for n, _ in self.fields):
            self.done = True
        elif tag == "form":
            self.fields = []


class Browser:
    def __init__(self):
        cookies = urllib.request.HTTPCookieProcessor(CookieJar())
        self.opener = urllib.request.build_opener(cookies)
        self.url, self.html = "", ""

    def open(self, path, data=None):
        url = urllib.parse.urljoin(self.url or BASE, path)
        body = None if data is None else urllib.parse.urlencode(data).encode()
        with self.opener.open(url, body, timeout=30) as response:
            content = response.read()
            self.url = response.geturl()
        if response.headers.get_content_type() == "text/html":
            self.html = content.decode("utf-8")
        return content

    @property
    def path(self):
        return urllib.parse.urlsplit(self.url).path

    def submit(self, **changes):
        """Sends the page's form back to the page, with `changes`."""
        fields = [(n, v) for n, v in Form(self.html).fields if n not in changes]
        self.open(self.url, fields + list(changes.items()))


def expect(condition, message):
    if not condition:
        raise AssertionError(message)


def port_in_use():
    with socket.socket() as sock:
        sock.settimeout(0.5)
        return sock.connect_ex((HOST, PORT)) == 0


def clean_environment():
    keep = ("SystemRoot", "SystemDrive", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA", "APPDATA")
    environment = {name: os.environ[name] for name in keep if name in os.environ}
    system = os.path.join(os.environ["SYSTEMROOT"], "System32")
    environment["PATH"] = system + os.pathsep + os.path.join(system, "WindowsPowerShell", "v1.0")
    return environment


def launch(folder):
    program = folder / "Stashy"
    environment = clean_environment() | {
        "STASHY_APPDATA": str(folder / "appdata"),
        "STASHY_PORT": str(PORT),
    }
    process = subprocess.Popen([str(program / "Stashy.exe"), "--no-window"], env=environment)
    for _ in range(120):
        if port_in_use():
            return process
        expect(process.poll() is None, "the program stopped while starting")
        time.sleep(0.5)
    stop(process)
    raise AssertionError("the program didn't answer within a minute")


def stop(process):
    process.terminate()
    process.wait(timeout=20)


def log_in(browser):
    browser.open("/accounts/login/")
    if browser.path == "/stashes/":
        browser.submit(select_stash="", name="test")
    expect(browser.path == "/accounts/login/", f"no PIN screen, got {browser.path}")
    browser.submit(password="1234")
    expect(browser.path != "/accounts/login/", "the PIN was refused")


def create_stash(browser):
    browser.open("/")
    expect(browser.path == "/stashes/create/", f"no create page, got {browser.path}")
    browser.submit(owner_name="Test", pin="1234", pin_confirm="1234")
    expect("recovery" in browser.html.lower(), "no recovery code was shown")


def walk_the_wizard(browser):
    changes = [{}, {"sheet": "Basic"}, {"skip": ""}, {"skip": ""}]
    for step, change in enumerate(changes, start=1):
        expect(browser.path == f"/welcome/{step}/", f"expected step {step}, got {browser.path}")
        browser.submit(**change)
    expect(browser.path == "/", f"the wizard ended on {browser.path}")


def check_pages(browser):
    assets = set()
    for page in PAGES:
        browser.open(page)
        expect(browser.path == page, f"{page} redirected to {browser.path}")
        assets.update(re.findall(r'(?:href|src)="(/static/[^"#]+)', browser.html))
    expect(assets, "the pages name no static files")
    for asset in sorted(assets):
        expect(browser.open(asset), f"{asset} is empty")
    return len(assets)


def check_exports(browser):
    csv = browser.open("/transactions/export/?format=csv")
    expect(b"Date" in csv.splitlines()[0], "the CSV has no header row")
    xlsx = browser.open("/transactions/export/?format=xlsx")
    expect(xlsx.startswith(b"PK"), "the XLSX isn't a workbook")


def install(folder):
    """The installer file, run in `folder` beside a copy of the zip."""
    for name in ("Stashy.zip", "Install or update Stashy.bat"):
        shutil.copy(DIST / name, folder / name)
    run = subprocess.run(
        ["cmd", "/c", str(folder / "Install or update Stashy.bat")],
        input="\n",
        capture_output=True,
        text=True,
        env=clean_environment(),
        timeout=300,
    )
    expect("wasn't installed" not in run.stdout, run.stdout)
    expect((folder / "Stashy" / "Stashy.exe").exists(), run.stdout + run.stderr)


def running(folder, use):
    """Starts the program, gives `use` a new browser, stops it."""
    process = launch(folder)
    try:
        use(Browser())
    finally:
        stop(process)


def main():
    expect((DIST / "Stashy.zip").exists(), "build the program first")
    expect(not port_in_use(), f"port {PORT} is busy")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name)
        stashes = folder / "Stashy data" / "stashes"
        install(folder)

        def first_launch(browser):
            create_stash(browser)
            log_in(browser)
            walk_the_wizard(browser)
            count = check_pages(browser)
            check_exports(browser)
            print(f"ok  first launch: new stash, wizard, {len(PAGES)} pages, {count} files")
            expect((stashes / "test" / "db.sqlite3").exists(), "the database is elsewhere")

            browser.open("/settings/data-folder/")
            browser.submit(folder=str(folder / "moved"), current_pin="1234")
            expect(browser.path == "/settings/", "the data wasn't moved")
            expect((folder / "moved" / "test" / "db.sqlite3").exists(), "no database moved")
            check_pages(browser)
            print("ok  the data folder moved, and the pages still open")

        running(folder, first_launch)

        def after_update(browser):
            log_in(browser)
            expect(browser.path == "/", f"the data was lost: landed on {browser.path}")
            print("ok  update: the installer replaced the program, the data stayed")

        install(folder)
        running(folder, after_update)


if __name__ == "__main__":
    try:
        main()
    except AssertionError as error:
        sys.exit(f"FAILED: {error}")
