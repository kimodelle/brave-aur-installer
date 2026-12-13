#!/usr/bin/env python3
"""Brave from the AUR - a small PyQt6 front-end, no AUR helper required.

Same pipeline and escalation rules as before, in Qt so it picks up the Plasma
(Breeze) platform theme on its own. Custom packages are kept in
~/.config/brave-aur-installer/packages.json.

Per install it:
  1. downloads the AUR snapshot
     https://aur.archlinux.org/cgit/aur.git/snapshot/<pkg>.tar.gz
  2. installs any missing runtime deps     (pacman -S --asdeps, as root)
  3. builds the package with makepkg       (as you, never as root)
  4. installs the built package            (pacman -U, as root)

Root steps use pkexec when a polkit agent answers, and fall back to sudo with a
password dialog in the window (Artix installs often have no polkit agent).
If neither exists, the app says which package to install.

The three Brave channels are built in. Any other AUR package can be added by
name: it is validated, checked against the AUR like a built-in channel, and
remembered across runs. Launching it again while it runs raises the existing
window instead of opening a second one.

Requires: python-pyqt6, base-devel, and either polkit with an agent or sudo.
"""

import ast
import glob
import json
import os
import queue
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import threading
import urllib.parse
import urllib.request

from PyQt6.QtCore import QObject, Qt, pyqtSignal
from PyQt6.QtGui import QPalette
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

APP_NAME = "Brave from the AUR"
APP_VERSION = "1.1.5"
REPO_URL = "https://github.com/kimodelle/brave-aur-installer"

UA = f"brave-aur-installer/{APP_VERSION}"
SNAPSHOT = "https://aur.archlinux.org/cgit/aur.git/snapshot/{pkg}.tar.gz"
AUR_RPC = "https://aur.archlinux.org/rpc/v5/info?arg[]={pkg}"
SERVER_NAME = "brave-aur-installer-qt"   # single-instance socket

# ------------------------------------------------------------ translations
# Every user-facing string is written once, in English, and looked up here.
# Placeholders are kept verbatim so a translation takes the same fields as its
# English original. English is the fallback: a missing key shows the original.
TRANSLATIONS = {
    "de": {
        # window chrome
        "Brave from the AUR": "Brave aus dem AUR",
        "Channel": "Kanal",
        "Brave - stable": "Brave – stabil",
        # product names: translated as themselves, so the gate sees them covered
        "Brave Beta": "Brave Beta",
        "Brave Nightly": "Brave Nightly",
        "Add AUR package": "AUR-Paket hinzufügen",
        "package name, e.g. brave-origin-bin": "Paketname, z. B. brave-origin-bin",
        "Add": "Hinzufügen",
        "Remove from list": "Aus der Liste entfernen",
        "Uninstall": "Deinstallieren",
        "Remove": "Entfernen",
        "About": "Über",
        "{pkg} (custom)": "{pkg} (eigenes Paket)",
        "Build & install": "Erstellen und installieren",
        "Rebuild / update": "Neu erstellen/aktualisieren",
        "Update to {latest}": "Aktualisieren auf {latest}",
        # status line
        "Type the name of an AUR package first.":
            "Bitte zuerst den Namen eines AUR-Pakets eingeben.",
        "Package names use letters, digits and @ . _ + - only.":
            "Paketnamen dürfen nur Buchstaben, Ziffern und @ . _ + - enthalten.",
        "{name} is already in the list.": "{name} steht bereits in der Liste.",
        "{pkg} is a built-in channel and stays in the list.":
            "{pkg} ist ein eingebauter Kanal und bleibt in der Liste.",
        "{pkg} was not found in the AUR; check the name.":
            "{pkg} wurde im AUR nicht gefunden; bitte den Namen prüfen.",
        "Checking {pkg} ...": "{pkg} wird geprüft…",
        "{pkg} is not installed.": "{pkg} ist nicht installiert.",
        " The AUR has {latest}.": " Im AUR ist {latest} verfügbar.",
        "Preparing {pkg} ...": "{pkg} wird vorbereitet…",
        "Removing {pkg} ...": "{pkg} wird entfernt…",
        "Failed: {exc}": "Fehlgeschlagen: {exc}",
        # log pane
        "could not save the package list: {exc}":
            "Die Paketliste konnte nicht gespeichert werden: {exc}",
        "'{name}' is not a valid AUR package name":
            "„{name}“ ist kein gültiger AUR-Paketname",
        "added {name} from the AUR": "{name} wurde aus dem AUR hinzugefügt",
        "removed {pkg} from the list; the package itself is untouched":
            "{pkg} wurde aus der Liste entfernt; das Paket selbst bleibt unangetastet",
        "could not read the installed version of {pkg}":
            "Die installierte Version von {pkg} konnte nicht gelesen werden.",
        "update check failed for {pkg}":
            "Aktualisierungsprüfung für {pkg} fehlgeschlagen",
        "{pkg} is not in the AUR (or the name is wrong)":
            "{pkg} ist nicht im AUR (oder der Name ist falsch)",
        "{pkg}: the AUR has {latest}, you have {version}":
            "{pkg}: im AUR ist {latest} verfügbar, installiert ist {version}",
        "{pkg}: AUR version {latest}, nothing newer":
            "{pkg}: AUR-Version {latest}, nichts Neueres",
        "ERROR: {exc}": "FEHLER: {exc}",
        "build directory kept for inspection: {path}":
            "Erstellungsverzeichnis bleibt zur Prüfung erhalten: {path}",
        "[terminated by signal {rc}]": "[durch Signal {rc} beendet]",
        "[exit code {rc}]": "[Rückgabewert {rc}]",
        "downloading {url}": "{url} wird heruntergeladen",
        "extracting PKGBUILD": "PKGBUILD wird entpackt",
        "running makepkg (downloads Brave, no compiler needed) ...":
            "makepkg wird ausgeführt (lädt Brave herunter, kein Compiler nötig)…",
        "installing {pkgfile} as root ...": "{pkgfile} wird als root installiert…",
        "installing missing dependencies: {deps}":
            "Fehlende Abhängigkeiten werden installiert: {deps}",
        "work directory: {work}": "Arbeitsverzeichnis: {work}",
        "installed. Start it from your application menu.":
            "Installiert. Das Programm steht nun im Anwendungsmenü bereit.",
        "{pkg} is not installed": "{pkg} ist nicht installiert",
        "removed. Browser profiles in ~/.config/BraveSoftware are untouched.":
            "Entfernt. Browserprofile in ~/.config/BraveSoftware bleiben unberührt.",
        # errors
        "authentication cancelled": "Authentifizierung abgebrochen",
        "download failed (network or AUR unavailable)":
            "Herunterladen fehlgeschlagen (Netzwerk oder AUR nicht erreichbar)",
        "unexpected snapshot layout":
            "Unerwartete Struktur des entpackten AUR-Pakets",
        "installing dependencies failed":
            "Installation der Abhängigkeiten fehlgeschlagen",
        "makepkg failed, see the log above":
            "makepkg fehlgeschlagen, siehe Protokoll oben",
        "makepkg produced no package file": "makepkg hat keine Paketdatei erzeugt",
        "pacman -U failed": "pacman -U fehlgeschlagen",
        "pacman -R failed": "pacman -R fehlgeschlagen",
        "required tool not found: {tool}": "benötigtes Programm nicht gefunden: {tool}",
        "run this as your normal user; makepkg refuses to build as root":
            "Das Programm muss als normaler Benutzer laufen; makepkg lässt sich "
            "nicht als root ausführen",
        "the password dialog never answered":
            "Der Passwortdialog hat nicht geantwortet.",
        "the password dialog failed: {exc}":
            "Der Passwortdialog ist fehlgeschlagen: {exc}",
        "sudo needs your password. It is kept in memory for this job only, "
        "so the second pacman step will not ask again.":
            "sudo benötigt Ihr Passwort. Es bleibt nur für diesen Vorgang im "
            "Speicher, der zweite pacman-Schritt fragt also nicht erneut.",
        "no polkit agent is running in this session, so pkexec cannot "
        "ask for a password; using sudo with an in-window password dialog":
            "In dieser Sitzung läuft kein polkit-Agent, pkexec kann also kein "
            "Passwort erfragen; stattdessen wird sudo mit einem Passwortdialog "
            "im Fenster verwendet",
        "pkexec could not authenticate: no polkit agent in this session, "
        "dialog dismissed, or not authorized":
            "pkexec konnte sich nicht authentifizieren: kein polkit-Agent in "
            "dieser Sitzung, Dialog abgebrochen oder nicht berechtigt",
        "falling back to sudo with an in-window password dialog":
            "stattdessen wird sudo mit Passwortdialog im Fenster verwendet",
        "sudo did not accept that password; it will be asked for again":
            "sudo hat das Passwort nicht akzeptiert; es wird erneut gefragt",
        "No way to run pacman as root is available.\n"
        "Install either:\n"
        "  sudo                    pacman -S sudo\n"
        "  polkit + an agent       pacman -S polkit polkit-kde-agent\n"
        "  (agent alternatives: polkit-gnome, mate-polkit, lxqt-policykit, xfce-polkit)":
            "Es gibt keine Möglichkeit, pacman als root auszuführen.\n"
            "Installieren Sie eines von beiden:\n"
            "  sudo                    pacman -S sudo\n"
            "  polkit + ein Agent      pacman -S polkit polkit-kde-agent\n"
            "  (Agent-Alternativen: polkit-gnome, mate-polkit, lxqt-policykit, xfce-polkit)",
        # dialogs and the note under the log pane
        "About {name}": "Über {name}",
        "Authentication required": "Authentifizierung erforderlich",
        "Authenticate": "Authentifizieren",
        "Cancel": "Abbrechen",
        "Remove {pkg}?": "„{pkg}“ entfernen?",
        "pacman -Rns also deletes the system files this package owns in /etc. "
        "Your browser profile in ~/.config/BraveSoftware stays.":
            "pacman -Rns löscht auch die Systemdateien des Pakets in /etc. "
            "Ihr Browserprofil in ~/.config/BraveSoftware bleibt erhalten.",
        "uninstall cancelled": "Deinstallation abgebrochen",
        "Close": "Schließen",
        "Done. You can close this window now.":
            "Fertig. Das Fenster kann jetzt geschlossen werden.",
        # cancel and close
        "cancelling the job ...": "Der Auftrag wird abgebrochen…",
        "Cancelling ...": "Wird abgebrochen…",
        "stopping the running command ...": "Der laufende Befehl wird beendet…",
        "job cancelled": "Der Auftrag wurde abgebrochen.",
        "Cancelled.": "Abgebrochen.",
        "Cancelled. You can close this window now.":
            "Abgebrochen. Das Fenster kann jetzt geschlossen werden.",
        "Still running": "Läuft noch",
        "A job is still running. Stop it and close the window?":
            "Es läuft noch ein Auftrag. Auftrag beenden und Fenster schließen?",
        "The package can be left half installed; you can run the job again.":
            "Das Paket kann unvollständig installiert sein; Sie können den Auftrag "
            "erneut starten.",
        "Stop and close": "Beenden und schließen",
        "Keep running": "Weiterlaufen lassen",
        "Builds the PKGBUILD from the AUR locally. The two pacman steps run "
        "through pkexec (password via your desktop's polkit agent), or through "
        "sudo with a password dialog in this window when no agent is running. "
        "Any AUR package can be added by name and is remembered for next time.":
            "Das PKGBUILD wird lokal aus dem AUR erstellt. Die beiden pacman-Schritte "
            "laufen über pkexec (Passwort über den polkit-Agent Ihrer "
            "Desktop-Umgebung) oder über sudo mit einem Passwortdialog in "
            "diesem Fenster, wenn kein Agent läuft. Jedes AUR-Paket lässt sich "
            "per Namen hinzufügen und bleibt für das nächste Mal gespeichert.",
        "Downloads, builds and installs Brave packages from the AUR with "
        "makepkg and pacman, without an AUR helper. The two root steps go "
        "through pkexec, or through sudo with a password dialog in the "
        "window when no polkit agent is running. MIT licensed.":
            "Lädt Brave-Pakete aus dem AUR herunter, erstellt sie und installiert "
            "sie mit makepkg und pacman, ganz ohne AUR-Helfer. Die beiden "
            "Root-Schritte laufen über pkexec oder, wenn kein polkit-Agent "
            "läuft, über sudo mit einem Passwortdialog im Fenster. MIT-Lizenz.",
    },
}


def normalize_language(tag):
    """'de_DE.UTF-8' -> 'de'; None when that language has no translation."""
    code = re.split(r"[._@]", (tag or "").strip().lower())[0]
    return code if code in TRANSLATIONS else None


def detect_language(argv):
    """--lang wins, then the usual locale variables (LANGUAGE is a list)."""
    for index, arg in enumerate(argv):
        if arg == "--lang":
            return normalize_language(argv[index + 1]) if index + 1 < len(argv) else None
        if arg.startswith("--lang="):
            return normalize_language(arg.partition("=")[2])
    for var in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        for tag in (os.environ.get(var) or "").split(":"):
            code = normalize_language(tag)
            if code:
                return code
    return None


def strip_language_args(argv):
    """Drop --lang <code> / --lang=<code> so Qt never sees them."""
    kept = []
    skip = False
    for arg in argv:
        if skip:
            skip = False
            continue
        if arg == "--lang":
            skip = True
            continue
        if arg.startswith("--lang="):
            continue
        kept.append(arg)
    return kept


APP_LANGUAGE = detect_language(sys.argv)


def _(text):
    """The text in the user's language, or the English original."""
    return TRANSLATIONS[APP_LANGUAGE].get(text, text) if APP_LANGUAGE else text


def _f(template, **fields):
    """Translate a string with placeholders, then fill them in."""
    return _(template).format(**fields)

CHANNELS = (
    ("brave-bin", "Brave - stable"),
    ("brave-beta-bin", "Brave Beta"),
    ("brave-nightly-bin", "Brave Nightly"),
)

BUILTIN_PACKAGES = frozenset(pkg for pkg, _ in CHANNELS)

PLACEHOLDER_RE = re.compile(r"\{(\w+)\}")


def check_translations(source_path=None, language="de"):
    """What would let an English string ship without its German text.

    Returns (kind, text) pairs and an empty list when the table matches the
    source exactly:
      missing - a string the source translates has no entry            (untranslated)
      stale   - an entry the source no longer translates                (fuzzy)
      broken  - an entry whose placeholders differ from the English one (fuzzy)
    Only strings passed to _() or _f() count, plus the channel labels, which
    channel_entries() translates generically.
    """
    path = source_path or os.path.abspath(__file__)
    with open(path, encoding="utf-8") as fh:
        tree = ast.parse(fh.read())
    table = TRANSLATIONS[language]

    used = set()
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and node.args):
            continue
        func = node.func
        if not (isinstance(func, ast.Name) and func.id in ("_", "_f")):
            continue
        arg = node.args[0]
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            used.add(arg.value)
        elif isinstance(arg, ast.Name):
            value = globals().get(arg.id)
            if isinstance(value, str):
                used.add(value)
    used.update(label for _, label in CHANNELS)

    problems = [("missing", key) for key in sorted(used - set(table))]
    problems += [("stale", key) for key in sorted(set(table) - used)]
    problems += [
        ("broken", key)
        for key in sorted(used & set(table))
        if set(PLACEHOLDER_RE.findall(key))
        != set(PLACEHOLDER_RE.findall(table[key]))
    ]
    return problems

# AUR package names: letters, digits and @ . _ + - only.
PACKAGE_NAME_RE = re.compile(r"[a-zA-Z0-9@._+-]{1,255}\Z")

AUTH_HELP = _(
    "No way to run pacman as root is available.\n"
    "Install either:\n"
    "  sudo                    pacman -S sudo\n"
    "  polkit + an agent       pacman -S polkit polkit-kde-agent\n"
    "  (agent alternatives: polkit-gnome, mate-polkit, lxqt-policykit, xfce-polkit)"
)

# Processes that provide the polkit authentication UI in a desktop session.
POLKIT_AGENTS = (
    "polkit-kde-authentication-agent",
    "polkit-gnome-authentication-agent",
    "polkit-mate-authentication-agent",
    "lxqt-policykit-agent",
    "xfce-polkit",
)

def polkit_agent_running():
    """True if something that can answer polkit prompts is running here."""
    try:
        res = subprocess.run(
            ["pgrep", "-f", "|".join(POLKIT_AGENTS)],
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        return False
    return bool(res.stdout.strip())


def root_argv(method, cmd):
    """Build the privileged command line for the chosen escalation method."""
    if method == "pkexec":
        return ["pkexec", *cmd]
    if method == "sudo":
        # -S reads the password from stdin, -p '' silences sudo's own prompt
        return ["sudo", "-S", "-p", "", *cmd]
    return list(cmd)


def installed_version(pkg):
    res = subprocess.run(["pacman", "-Q", pkg], capture_output=True, text=True)
    if res.returncode == 0 and res.stdout.split():
        return res.stdout.split()[1]
    return None


def aur_version(pkg, timeout=6.0):
    """Newest version the AUR knows for pkg, or None. Raises on network errors."""
    url = AUR_RPC.format(pkg=urllib.parse.quote(pkg))
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        payload = json.load(response)
    results = payload.get("results") or []
    return results[0].get("Version") if results else None


def _fallback_newer(candidate, installed):
    """Rough pacman version comparison, only if vercmp is unavailable."""
    def key(version):
        epoch, sep, rest = version.rpartition(":")
        if not sep:
            epoch, rest = "0", version
        pkgver, _, rel = rest.partition("-")
        parts = [
            (0, int(chunk)) if chunk.isdigit() else (1, chunk)
            for chunk in re.findall(r"\d+|[A-Za-z]+", pkgver)
        ]
        return int(epoch or 0), parts, rel

    try:
        return key(candidate) > key(installed)
    except (ValueError, TypeError):
        return False


def version_newer(candidate, installed):
    """True when candidate is a newer package version than installed."""
    if not candidate or not installed or candidate == installed:
        return False
    try:
        res = subprocess.run(
            ["vercmp", candidate, installed],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if res.returncode == 0 and res.stdout.strip():
            return int(res.stdout.strip()) > 0
    except (FileNotFoundError, subprocess.SubprocessError, ValueError):
        pass
    return _fallback_newer(candidate, installed)


def xdg_dir(env, fallback):
    return os.environ.get(env) or os.path.expanduser(fallback)


class Bridge(QObject):
    """Marshals worker-thread results onto the GUI thread."""

    log = pyqtSignal(str)
    status = pyqtSignal(str)
    finished = pyqtSignal()
    aur_result = pyqtSignal(str, object)
    installed_result = pyqtSignal(str, object, bool)
    ask_password = pyqtSignal(str)


def raise_running_instance(timeout=400):
    """Ask an already-running copy to come forward. True when one answered."""
    socket = QLocalSocket()
    socket.connectToServer(SERVER_NAME)
    if not socket.waitForConnected(timeout):
        socket.abort()
        return False
    socket.write(b"raise\n")
    socket.flush()
    socket.waitForBytesWritten(timeout)
    socket.disconnectFromServer()
    return True


def serve_single_instance(window):
    """Own the single-instance name, or return None if a copy already does.

    Later launches connect to this server; bring_forward() then raises the
    window they should be talking to.
    """
    server = QLocalServer(window)

    def bring_forward():
        while server.hasPendingConnections():
            connection = server.nextPendingConnection()
            connection.readyRead.connect(connection.readAll)
            connection.disconnected.connect(connection.deleteLater)
        window.showNormal()
        window.raise_()
        window.activateWindow()

    if not server.listen(SERVER_NAME):
        if raise_running_instance():            # a live copy owns the name
            server.deleteLater()
            return None
        QLocalServer.removeServer(SERVER_NAME)  # socket left behind by a crash
        if not server.listen(SERVER_NAME):
            server.deleteLater()
            return None
    server.newConnection.connect(bring_forward)
    return server


class JobCancelled(Exception):
    """The user pressed Cancel; the job stops before its next step."""


def _pump_output(stream, lines):
    """Feed command output to a queue, so the caller can watch for Cancel."""
    try:
        for line in stream:
            lines.put(line)
    except (OSError, ValueError):
        pass
    finally:
        lines.put(None)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.server = None
        self.busy = False
        self.job_failed = False
        self.job_cancelled = False
        self.cancel_event = threading.Event()
        self.proc = None          # the command running right now, if any
        self.build_dir = None
        self.root_method_name = None
        self.sudo_secret = None
        self.last_output = ""
        self.aur_versions = {}    # pkg -> newest version the AUR reported
        self.aur_missing = set()  # pkg -> the AUR has no such package
        self.installed = {}       # pkg -> installed version, or None if absent
        self.newer = set()        # pkgs whose installed copy is older than the AUR
        self.checking = set()     # (kind, pkg) checks running right now
        self.check_again = set()  # requests that arrived while theirs was running
        self.check_lock = threading.Lock()
        self._pw_holder = {}
        self._pw_event = threading.Event()

        self.custom = self.load_custom_packages()   # names, oldest first

        # Every GUI update goes through queued signals, so nothing is painted
        # from a worker thread and worker output keeps its order.
        self.bridge = Bridge()
        queued = Qt.ConnectionType.QueuedConnection
        self.bridge.log.connect(self.append_log, queued)
        self.bridge.status.connect(self.status_label_set, queued)
        self.bridge.finished.connect(self.on_job_finished, queued)
        self.bridge.aur_result.connect(self.apply_aur_result, queued)
        self.bridge.installed_result.connect(self.apply_installed_result, queued)
        self.bridge.ask_password.connect(self.show_password_dialog, queued)

        self.build_ui()

    # ---------------------------------------------------------------- UI
    def build_ui(self):
        self.setWindowTitle(_(APP_NAME))
        self.resize(760, 560)

        central = QWidget()
        self.setCentralWidget(central)
        box = QVBoxLayout(central)
        box.setContentsMargins(14, 14, 14, 14)
        box.setSpacing(10)

        picker = QHBoxLayout()
        picker.addWidget(QLabel(_("Channel")))
        self.channel_box = QComboBox()
        for pkg, label in self.channel_entries():
            self.channel_box.addItem(label, pkg)
        self.channel_box.setCurrentIndex(0)
        self.channel_box.currentIndexChanged.connect(lambda *_: self.channel_changed())
        picker.addWidget(self.channel_box, 1)
        box.addLayout(picker)

        custom = QHBoxLayout()
        custom.addWidget(QLabel(_("Add AUR package")))
        self.custom_entry = QLineEdit()
        self.custom_entry.setPlaceholderText(_("package name, e.g. brave-origin-bin"))
        self.custom_entry.returnPressed.connect(self.add_custom_package)
        custom.addWidget(self.custom_entry, 1)
        self.add_btn = QPushButton(_("Add"))
        self.add_btn.clicked.connect(self.add_custom_package)
        custom.addWidget(self.add_btn)
        self.forget_btn = QPushButton(_("Remove from list"))
        self.forget_btn.setEnabled(False)
        self.forget_btn.clicked.connect(self.forget_custom_package)
        custom.addWidget(self.forget_btn)
        box.addLayout(custom)

        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        self.status_label.setVisible(False)  # only while it has something to say
        box.addWidget(self.status_label)

        actions = QHBoxLayout()
        self.install_btn = QPushButton()
        self.install_btn.setDefault(True)
        self.install_btn.clicked.connect(lambda *_: self.start(self.do_install))
        self.remove_btn = QPushButton(_("Uninstall"))
        self.remove_btn.clicked.connect(lambda *_: self.request_uninstall())
        self.spinner = QProgressBar()
        self.spinner.setRange(0, 0)          # indeterminate
        self.spinner.setTextVisible(False)
        self.spinner.setMaximumWidth(140)
        self.spinner.setVisible(False)
        self.cancel_btn = QPushButton(_("Cancel"))
        self.cancel_btn.setVisible(False)    # only while a job runs
        self.cancel_btn.clicked.connect(lambda *_: self.cancel_job())
        actions.addWidget(self.install_btn)
        actions.addWidget(self.remove_btn)
        actions.addWidget(self.spinner)
        actions.addWidget(self.cancel_btn)
        actions.addStretch(1)
        self.about_btn = QPushButton(_("About"))
        self.about_btn.setFlat(True)
        self.about_btn.clicked.connect(lambda *_: self.show_about())
        actions.addWidget(self.about_btn)
        box.addLayout(actions)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        font = self.log_view.font()
        font.setStyleHint(font.StyleHint.Monospace)
        font.setFamily("monospace")
        self.log_view.setFont(font)
        # Whenever the transcript grows, follow it to the end.
        self.log_view.verticalScrollBar().rangeChanged.connect(self.follow_log_end)
        box.addWidget(self.log_view, 1)

        # Shown when a job ends, under the log that has stopped moving.
        self.done_label = QLabel()
        self.done_label.setWordWrap(True)
        self.done_label.setVisible(False)
        box.addWidget(self.done_label)

        note = QLabel(
            _(
                "Builds the PKGBUILD from the AUR locally. The two pacman steps run "
                "through pkexec (password via your desktop's polkit agent), or through "
                "sudo with a password dialog in this window when no agent is running. "
                "Any AUR package can be added by name and is remembered for next time."
            )
        )
        note.setWordWrap(True)
        palette = note.palette()
        palette.setColor(
            QPalette.ColorRole.WindowText, palette.color(QPalette.ColorRole.PlaceholderText)
        )
        note.setPalette(palette)
        box.addWidget(note)

        self.refresh_state()

    def channel_entries(self):
        """Built-in channels followed by the custom packages, as (pkg, label)."""
        return [(pkg, _(label)) for pkg, label in CHANNELS] + [
            (pkg, _f("{pkg} (custom)", pkg=pkg)) for pkg in self.custom
        ]

    def current(self):
        """The selected (package, label); the combo box is the only store."""
        pkg = self.channel_box.currentData()
        if not pkg:
            return CHANNELS[0]
        return pkg, self.channel_box.currentText()

    # ------------------------------------------------------------ about
    def about_dialog(self):
        """The About box, built on demand so its contents can be inspected."""
        dialog = QDialog(self)
        dialog.setWindowTitle(_f("About {name}", name=_(APP_NAME)))
        dialog.setModal(True)
        dialog.setMinimumWidth(480)
        layout = QVBoxLayout(dialog)
        layout.setSpacing(10)

        heading = QLabel(f"<h3>{_(APP_NAME)} {APP_VERSION}</h3>")
        layout.addWidget(heading)

        summary = QLabel(
            _(
                "Downloads, builds and installs Brave packages from the AUR with "
                "makepkg and pacman, without an AUR helper. The two root steps go "
                "through pkexec, or through sudo with a password dialog in the "
                "window when no polkit agent is running. MIT licensed."
            )
        )
        summary.setWordWrap(True)
        layout.addWidget(summary)

        link = QLabel(f'<a href="{REPO_URL}">{REPO_URL}</a>')
        link.setOpenExternalLinks(True)
        link.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        layout.addWidget(link)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        # Qt's own translations are not installed on every system, so the
        # standard buttons are labelled here instead of by Qt.
        buttons.button(QDialogButtonBox.StandardButton.Close).setText(_("Close"))
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        return dialog

    def show_about(self):
        self.about_dialog().exec()

    # ------------------------------------------------- custom packages
    def custom_config_path(self):
        path = os.path.join(xdg_dir("XDG_CONFIG_HOME", "~/.config"), "brave-aur-installer")
        os.makedirs(path, exist_ok=True)
        return os.path.join(path, "packages.json")

    def load_custom_packages(self):
        """Package names saved by earlier runs, oldest first, de-duplicated."""
        try:
            with open(self.custom_config_path(), encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            return []
        names = data.get("custom") if isinstance(data, dict) else None
        if not isinstance(names, list):
            return []
        return [
            name
            for name in dict.fromkeys(names)
            if isinstance(name, str)
            and PACKAGE_NAME_RE.fullmatch(name)
            and name not in BUILTIN_PACKAGES
        ]

    def save_custom_packages(self):
        try:
            with open(self.custom_config_path(), "w", encoding="utf-8") as fh:
                json.dump({"custom": self.custom}, fh, indent=2)
                fh.write("\n")
        except OSError as exc:
            self.log(_f("could not save the package list: {exc}", exc=exc))

    def rebuild_channels(self, select_pkg=None):
        """Rebuild the combo box from the built-in channels plus the custom ones."""
        wanted = select_pkg or self.current()[0]
        entries = self.channel_entries()
        index = next(
            (i for i, (pkg, _) in enumerate(entries) if pkg == wanted), 0
        )
        self.channel_box.blockSignals(True)
        try:
            self.channel_box.clear()
            for pkg, label in entries:
                self.channel_box.addItem(label, pkg)
            self.channel_box.setCurrentIndex(index)
        finally:
            self.channel_box.blockSignals(False)

    def add_custom_package(self):
        name = (self.custom_entry.text() or "").strip().lower()
        if not name:
            self.set_status(_("Type the name of an AUR package first."))
            return
        if not PACKAGE_NAME_RE.fullmatch(name):
            self.log(_f("'{name}' is not a valid AUR package name", name=name))
            self.set_status(_("Package names use letters, digits and @ . _ + - only."))
            return
        if name in BUILTIN_PACKAGES or name in self.custom:
            self.rebuild_channels(select_pkg=name)
            self.custom_entry.setText("")
            self.set_status(_f("{name} is already in the list.", name=name))
            return

        self.custom.append(name)
        self.save_custom_packages()
        self.rebuild_channels(select_pkg=name)
        self.custom_entry.setText("")
        self.log(_f("added {name} from the AUR", name=name))
        self.refresh_state()
        self.check_package(name)

    def forget_custom_package(self):
        pkg = self.current()[0]
        if pkg in BUILTIN_PACKAGES:
            self.set_status(_f("{pkg} is a built-in channel and stays in the list.", pkg=pkg))
            return
        self.custom = [name for name in self.custom if name != pkg]
        self.aur_versions.pop(pkg, None)
        self.aur_missing.discard(pkg)
        self.installed.pop(pkg, None)
        self.newer.discard(pkg)
        self.save_custom_packages()
        self.rebuild_channels(select_pkg=CHANNELS[0][0])
        self.log(_f("removed {pkg} from the list; the package itself is untouched", pkg=pkg))
        self.refresh_state()

    # ------------------------------------------------------------ state
    def refresh_state(self):
        """Repaint from what the background checks last reported.

        Nothing here runs pacman or vercmp: those answers are cached, so a
        repaint costs nothing however often it happens.
        """
        pkg = self.current()[0]
        version = self.installed.get(pkg)
        latest = self.aur_versions.get(pkg)
        newer = pkg in self.newer
        missing = pkg in self.aur_missing

        self.forget_btn.setEnabled(pkg not in BUILTIN_PACKAGES and not self.busy)
        # A package the AUR cannot find would only fail at download time, so
        # Install stays off for it. It also stays off while a job runs.
        self.install_btn.setEnabled(not self.busy and not missing)

        if missing:
            self.show_status(_f("{pkg} was not found in the AUR; check the name.", pkg=pkg))
            self.install_btn.setText(_("Build & install"))
            self.remove_btn.setEnabled(bool(version) and not self.busy)
            return

        if pkg not in self.installed:
            self.show_status(_f("Checking {pkg} ...", pkg=pkg))
            self.install_btn.setText(_("Build & install"))
            self.remove_btn.setEnabled(False)
            return

        if version:
            # The terminal below already reports the installed version, so this
            # line stays quiet (and hidden) for a package that is present.
            self.show_status("")
            if newer:
                self.install_btn.setText(_f("Update to {latest}", latest=latest))
            else:
                self.install_btn.setText(_("Rebuild / update"))
            self.remove_btn.setEnabled(not self.busy)
        else:
            status = _f("{pkg} is not installed.", pkg=pkg)
            if latest:
                status += _f(" The AUR has {latest}.", latest=latest)
            self.show_status(status)
            self.install_btn.setText(_("Build & install"))
            self.remove_btn.setEnabled(False)

    def channel_changed(self):
        """New channel selected: repaint from cache, then look it up again."""
        self.refresh_state()
        self.check_package(self.current()[0])

    def check_package(self, pkg):
        """Ask pacman and the AUR about pkg, both off the GUI thread."""
        self.start_installed_check(pkg)
        self.start_update_check(pkg)

    def _background(self, key, work, failure):
        """Run work() on a daemon thread, at most one per key at a time.

        A request that arrives while its predecessor still runs is repeated
        afterwards, so the answer applied last is never the older one.
        """
        with self.check_lock:
            if key in self.checking:
                self.check_again.add(key)
                return
            self.checking.add(key)

        def runner():
            try:
                work()
            except Exception as exc:  # noqa: BLE001 - a failed check is not fatal
                self.log(f"{failure}: {exc}")
            finally:
                with self.check_lock:
                    self.checking.discard(key)
                    again = key in self.check_again
                    self.check_again.discard(key)
                if again:
                    self._background(key, work, failure)

        threading.Thread(target=runner, daemon=True).start()

    def start_installed_check(self, pkg):
        """Read the installed version off the GUI thread (pacman -Q, vercmp)."""
        def work():
            version = installed_version(pkg)
            latest = self.aur_versions.get(pkg)
            newer = bool(version and latest and version_newer(latest, version))
            self.bridge.installed_result.emit(pkg, version, newer)

        self._background(("installed", pkg), work,
                         _f("could not read the installed version of {pkg}", pkg=pkg))

    def start_update_check(self, pkg):
        """Ask the AUR for the newest version of pkg, off the GUI thread.

        Called at startup, on every channel change and after adding a package.
        The AUR answer and the local version are both reported from here, so
        the verdict never needs pacman on the GUI thread.
        """
        def work():
            try:
                latest = aur_version(pkg)
            except Exception:  # noqa: BLE001 - still report the local state
                self.start_installed_check(pkg)
                raise
            version = installed_version(pkg)
            newer = bool(version and latest and version_newer(latest, version))
            self.bridge.installed_result.emit(pkg, version, newer)
            self.bridge.aur_result.emit(pkg, latest)
            if not latest:
                self.log(_f("{pkg} is not in the AUR (or the name is wrong)", pkg=pkg))
            elif newer:
                self.log(_f("{pkg}: the AUR has {latest}, you have {version}",
                            pkg=pkg, latest=latest, version=version))
            else:
                self.log(_f("{pkg}: AUR version {latest}, nothing newer",
                            pkg=pkg, latest=latest))

        self._background(("aur", pkg), work,
                         _f("update check failed for {pkg}", pkg=pkg))

    def apply_installed_result(self, pkg, version, newer):
        """GUI-thread side of the pacman query: record it, then repaint."""
        self.installed[pkg] = version
        if newer:
            self.newer.add(pkg)
        else:
            self.newer.discard(pkg)
        self.refresh_state()

    def apply_aur_result(self, pkg, latest):
        """GUI-thread side of a check: record the AUR answer, then repaint."""
        if latest:
            self.aur_missing.discard(pkg)
            self.aur_versions[pkg] = latest
        else:
            self.aur_versions.pop(pkg, None)
            self.aur_missing.add(pkg)
        self.refresh_state()

    # -------------------------------------------------------------- log
    def log(self, text):
        self.bridge.log.emit(text)        # queued when called off-thread

    def append_log(self, text):
        self.log_view.appendPlainText(text)

    def follow_log_end(self, _minimum, maximum):
        """Keep the newest output in view: the pane grows, the bar goes down."""
        self.log_view.verticalScrollBar().setValue(maximum)

    def set_status(self, text):
        self.bridge.status.emit(text)

    def status_label_set(self, text):
        self.show_status(text)

    def show_status(self, text):
        """Put text in the status line; hide the row while it is empty."""
        self.status_label.setText(text)
        self.status_label.setVisible(bool(text))

    # ------------------------------------------------------- job control
    def start(self, fn):
        if self.busy:
            return
        self.busy = True
        self.job_failed = False
        self.job_cancelled = False
        self.cancel_event.clear()
        self.done_label.setVisible(False)
        self.spinner.setVisible(True)
        self.cancel_btn.setVisible(True)
        self.cancel_btn.setEnabled(True)
        self.set_controls_enabled(False)
        threading.Thread(target=self._wrap, args=(fn,), daemon=True).start()

    def set_controls_enabled(self, enabled):
        self.install_btn.setEnabled(enabled)
        self.remove_btn.setEnabled(enabled)
        self.add_btn.setEnabled(enabled)
        self.forget_btn.setEnabled(enabled)
        self.channel_box.setEnabled(enabled)
        self.custom_entry.setEnabled(enabled)

    def _wrap(self, fn):
        try:
            fn()
        except JobCancelled:
            self.job_cancelled = True
            self.log(_("job cancelled"))
            self.set_status(_("Cancelled."))
        except Exception as exc:  # noqa: BLE001 - shown in the window
            self.job_failed = True
            self.log(_f("ERROR: {exc}", exc=exc))
            self.set_status(_f("Failed: {exc}", exc=exc))
            if self.build_dir and os.path.isdir(self.build_dir):
                self.log(_f("build directory kept for inspection: {path}",
                            path=self.build_dir))
        finally:
            self.sudo_secret = None  # the password lives only for this job
            self.proc = None
            self.bridge.finished.emit()

    def on_job_finished(self):
        self.busy = False
        self.spinner.setVisible(False)
        self.cancel_btn.setVisible(False)
        self.set_controls_enabled(True)
        self.refresh_state()
        if self.job_cancelled:
            self.done_label.setText(_("Cancelled. You can close this window now."))
            self.done_label.setVisible(True)
        elif not self.job_failed:    # start() already hid it for a failed job
            self.announce_finished()
        self.start_installed_check(self.current()[0])  # the job may have changed it

    def cancel_job(self):
        """Stop the job: kill the running command, stop before the next step."""
        if not self.busy or self.cancel_event.is_set():
            return
        self.cancel_btn.setEnabled(False)
        self.set_status(_("Cancelling ..."))
        self.log(_("cancelling the job ..."))
        self.cancel_event.set()

    def closeEvent(self, event):
        """Ask before a running job is thrown away with the window."""
        if self.busy and not self.confirm_close():
            event.ignore()
            return
        if self.busy:
            # Close now: stop the command here, the worker thread cannot wait.
            self.cancel_event.set()
            if self.proc is not None:
                self.stop_process(self.proc)
        event.accept()

    def confirm_close(self):
        """True when the user wants to stop the job and close the window."""
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle(_("Still running"))
        box.setText(_("A job is still running. Stop it and close the window?"))
        box.setInformativeText(
            _("The package can be left half installed; you can run the job again.")
        )
        stop = box.addButton(_("Stop and close"), QMessageBox.ButtonRole.DestructiveRole)
        keep = box.addButton(_("Keep running"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(keep)
        box.exec()
        agreed = box.clickedButton() is stop
        box.deleteLater()
        return agreed

    def announce_finished(self):
        """Say the job is over, so the user knows the window can be closed.

        The status line cannot carry this: the checks that follow a job repaint
        it within a second. This label stays until the next job starts.
        """
        self.done_label.setText(_("Done. You can close this window now."))
        self.done_label.setVisible(True)

    # ----------------------------------------------------- privileges
    def ask_password(self, message):
        """Password from a modal dialog. Worker thread waits here; None = cancel."""
        if threading.current_thread() is threading.main_thread():
            # The dialog is shown by the GUI thread; waiting for it here would
            # deadlock on the queued signal that is supposed to open it.
            raise RuntimeError("ask_password must be called from a worker thread")
        holder = {}
        event = threading.Event()
        self._pw_holder = holder
        self._pw_event = event
        self.bridge.ask_password.emit(message)
        if not event.wait(600):
            raise RuntimeError(_("the password dialog never answered"))
        if holder.get("error"):
            raise RuntimeError(
                _f("the password dialog failed: {exc}", exc=holder["error"])
            )
        return holder.get("password")

    def show_password_dialog(self, message):
        """Runs on the GUI thread; never raises back into the worker."""
        holder = self._pw_holder
        try:
            dialog = QDialog(self)
            dialog.setWindowTitle(_("Authentication required"))
            dialog.setModal(True)
            dialog.setMinimumWidth(420)
            layout = QVBoxLayout(dialog)
            label = QLabel(message)
            label.setWordWrap(True)
            layout.addWidget(label)
            entry = QLineEdit()
            entry.setEchoMode(QLineEdit.EchoMode.Password)
            layout.addWidget(entry)
            buttons = QDialogButtonBox(
                QDialogButtonBox.StandardButton.Ok
                | QDialogButtonBox.StandardButton.Cancel
            )
            buttons.button(QDialogButtonBox.StandardButton.Ok).setText(_("Authenticate"))
            buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(_("Cancel"))
            layout.addWidget(buttons)
            buttons.accepted.connect(dialog.accept)
            buttons.rejected.connect(dialog.reject)
            entry.returnPressed.connect(dialog.accept)
            entry.setFocus()
            accepted = dialog.exec() == QDialog.DialogCode.Accepted
            holder["password"] = entry.text() if accepted else None
            dialog.deleteLater()
        except Exception as exc:  # never leave the worker thread waiting
            holder["error"] = exc
        finally:
            self._pw_event.set()

    def root_method(self):
        """Pick pkexec when a polkit agent can answer, else sudo. Cached."""
        if self.root_method_name:
            return self.root_method_name
        have_pkexec = shutil.which("pkexec") is not None
        have_sudo = shutil.which("sudo") is not None
        if have_pkexec and polkit_agent_running():
            self.root_method_name = "pkexec"
        elif have_sudo:
            self.root_method_name = "sudo"
            if have_pkexec:
                self.log(
                    _(
                        "no polkit agent is running in this session, so pkexec cannot "
                        "ask for a password; using sudo with an in-window password dialog"
                    )
                )
        elif have_pkexec:
            self.root_method_name = "pkexec"  # no agent detected, but try anyway
        else:
            raise RuntimeError(AUTH_HELP)
        return self.root_method_name

    def sudo_password(self, cmd):
        """Password for sudo, remembered for the rest of the job.

        None when sudo needs no password, a string to feed on stdin, or False
        if the user cancelled. sudo has no tty timestamp here, so every call
        would prompt again; caching it means one prompt per job.
        """
        if self.sudo_secret:
            return self.sudo_secret
        if subprocess.run(["sudo", "-n", "true"], capture_output=True).returncode == 0:
            return None
        password = self.ask_password(
            _(
                "sudo needs your password. It is kept in memory for this job only, "
                "so the second pacman step will not ask again."
            )
            + "\n\n" + " ".join(cmd)
        )
        if not password:
            return False
        self.sudo_secret = password
        return password

    def sudo_password_rejected(self, password):
        """True when sudo refuses this password.

        sudo prints its refusals in the system language, so the text cannot be
        matched. The exit code can: `sudo -v` only checks the password, and it
        fails in every language when the password is wrong.
        """
        if not password:
            return False
        try:
            res = subprocess.run(
                ["sudo", "-S", "-v", "-p", ""],
                input=password + "\n",
                text=True,
                capture_output=True,
            )
        except OSError:
            return False  # cannot ask; the command's own error says enough
        return res.returncode != 0

    # --------------------------------------------------------- helpers
    def execute(self, cmd, cwd=None, as_root=False):
        """Run one command, escalating for root steps."""
        if not as_root:
            rc = self._spawn(cmd, cwd=cwd)
            if self.cancel_event.is_set():
                raise JobCancelled()
            return rc

        method = self.root_method()
        password = self.sudo_password(cmd) if method == "sudo" else None
        if password is False:
            raise RuntimeError(_("authentication cancelled"))
        rc = self._spawn(cmd, cwd=cwd, method=method, password=password)

        if method == "pkexec" and rc in (126, 127):
            self.log(
                _(
                    "pkexec could not authenticate: no polkit agent in this session, "
                    "dialog dismissed, or not authorized"
                )
            )
            if shutil.which("sudo") is None:
                raise RuntimeError(AUTH_HELP)
            self.log(_("falling back to sudo with an in-window password dialog"))
            method = self.root_method_name = "sudo"
            password = self.sudo_password(cmd)
            if password is False:
                raise RuntimeError("authentication cancelled")
            rc = self._spawn(cmd, cwd=cwd, method=method, password=password)

        # Only the failing case is checked: sudo's output text is useless here
        # because it is translated, so ask sudo again and use its exit code.
        if self.cancel_event.is_set():
            raise JobCancelled()
        if method == "sudo" and rc and self.sudo_password_rejected(password):
            self.sudo_secret = None
            self.log(_("sudo did not accept that password; it will be asked for again"))
        return rc

    def _spawn(self, cmd, cwd=None, method=None, password=None):
        argv = root_argv(method, cmd)
        self.log("$ " + " ".join(shlex.quote(c) for c in argv))
        proc = subprocess.Popen(
            argv,
            cwd=cwd,
            stdin=subprocess.PIPE if password is not None else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            start_new_session=True,  # own process group: Cancel reaches every child
        )
        self.proc = proc
        if password is not None:
            try:
                proc.stdin.write(password + "\n")
                proc.stdin.flush()
                proc.stdin.close()
            except (BrokenPipeError, ValueError):
                pass
        lines = queue.Queue()
        threading.Thread(
            target=_pump_output, args=(proc.stdout, lines), daemon=True
        ).start()
        tail = []
        try:
            while True:
                if self.cancel_event.is_set():
                    self.stop_process(proc)
                    break
                try:
                    line = lines.get(timeout=0.2)
                except queue.Empty:
                    continue
                if line is None:
                    break
                clean = line.rstrip("\n").replace("\r", "")
                tail.append(clean)
                self.log(clean)
        finally:
            self.proc = None
        self.last_output = "\n".join(tail)
        rc = proc.wait()
        if rc < 0:
            self.log(_f("[terminated by signal {rc}]", rc=-rc))
        elif rc:
            self.log(_f("[exit code {rc}]", rc=rc))
        return rc

    def stop_process(self, proc):
        """Stop the command and every child it started (makepkg, fakeroot)."""
        self.log(_("stopping the running command ..."))
        try:
            os.killpg(proc.pid, signal.SIGTERM)  # the group id is the pid
        except (ProcessLookupError, PermissionError):
            try:
                proc.terminate()
            except OSError:
                return
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                try:
                    proc.kill()
                except OSError:
                    pass

    def cache_dir(self):
        path = os.path.join(xdg_dir("XDG_CACHE_HOME", "~/.cache"), "brave-aur-installer")
        os.makedirs(path, exist_ok=True)
        return path

    def fetch(self, url, dest):
        self.log(_f("downloading {url}", url=url))
        curl = shutil.which("curl")
        if curl:
            if self.execute([curl, "-fL", "--retry", "2", "-A", UA, "-o", dest, url]):
                raise RuntimeError(_("download failed (network or AUR unavailable)"))
            return

        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as resp, open(dest, "wb") as fh:
            shutil.copyfileobj(resp, fh)

    @staticmethod
    def deps_from_srcinfo(srcdir):
        path = os.path.join(srcdir, ".SRCINFO")
        names = []
        if not os.path.exists(path):
            return names
        keys = ("depends =", "makedepends =", "checkdepends =")
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                for key in keys:
                    if line.startswith(key):
                        dep = line[len(key):].strip().split(":")[0]
                        dep = re.sub(r"[<>=].*$", "", dep).strip()
                        if dep and dep not in names:
                            names.append(dep)
        return names

    def missing_deps(self, deps):
        if not deps:
            return []
        res = subprocess.run(["pacman", "-T", *deps], capture_output=True, text=True)
        return [line.strip() for line in res.stdout.splitlines() if line.strip()]

    # ----------------------------------------------------------- jobs
    def do_install(self):
        pkg, label = self.current()
        if os.geteuid() == 0:
            raise RuntimeError(_("run this as your normal user; makepkg refuses to build as root"))
        for tool in ("makepkg", "pacman", "fakeroot"):
            if not shutil.which(tool):
                raise RuntimeError(_f("required tool not found: {tool}", tool=tool))
        self.root_method()  # raises with install instructions if nothing can escalate

        self.set_status(_f("Preparing {pkg} ...", pkg=pkg))
        work = tempfile.mkdtemp(prefix=f"{pkg}-", dir=self.cache_dir())
        self.build_dir = work
        self.log(f"=== {label} ({pkg}) ===")
        self.log(_f("work directory: {work}", work=work))

        tarball = os.path.join(work, f"{pkg}.tar.gz")
        self.fetch(SNAPSHOT.format(pkg=pkg), tarball)

        self.log(_("extracting PKGBUILD"))
        with tarfile.open(tarball) as tf:
            try:
                tf.extractall(work, filter="data")
            except TypeError:  # python < 3.12
                tf.extractall(work)
        srcdir = os.path.join(work, pkg)
        if not os.path.isdir(srcdir):
            raise RuntimeError(_("unexpected snapshot layout"))

        missing = self.missing_deps(self.deps_from_srcinfo(srcdir))
        if missing:
            self.log(_f("installing missing dependencies: {deps}", deps=" ".join(missing)))
            if self.execute(["pacman", "-S", "--needed", "--asdeps", "--noconfirm", *missing],
                            as_root=True):
                raise RuntimeError(_("installing dependencies failed"))

        self.log(_("running makepkg (downloads Brave, no compiler needed) ..."))
        if self.execute(["makepkg", "-f", "--noconfirm", "--noprogressbar"], cwd=srcdir):
            raise RuntimeError(_("makepkg failed, see the log above"))

        built = [
            path
            for path in glob.glob(os.path.join(srcdir, "*.pkg.tar.*"))
            if not path.endswith((".sig", ".part"))
        ]
        if not built:
            raise RuntimeError(_("makepkg produced no package file"))
        pkgfile = max(built, key=os.path.getmtime)

        self.log(_f("installing {pkgfile} as root ...", pkgfile=os.path.basename(pkgfile)))
        if self.execute(["pacman", "-U", "--noconfirm", pkgfile], as_root=True):
            raise RuntimeError(_("pacman -U failed"))

        shutil.rmtree(work, ignore_errors=True)
        self.build_dir = None
        self.log(_("installed. Start it from your application menu."))

    def request_uninstall(self):
        """Ask first. pacman -Rns cannot be undone, so one click is not enough."""
        if self.busy:
            return
        pkg = self.current()[0]
        if not self.confirm_uninstall(pkg):
            self.log(_("uninstall cancelled"))
            return
        self.start(self.do_uninstall)

    def confirm_uninstall(self, pkg):
        """Modal question on the GUI thread; True means the user agreed."""
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle(_("Uninstall"))
        box.setText(_f("Remove {pkg}?", pkg=pkg))
        box.setInformativeText(
            _(
                "pacman -Rns also deletes the system files this package owns in /etc. "
                "Your browser profile in ~/.config/BraveSoftware stays."
            )
        )
        remove = box.addButton(_("Remove"), QMessageBox.ButtonRole.DestructiveRole)
        cancel = box.addButton(_("Cancel"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(cancel)
        box.exec()
        agreed = box.clickedButton() is remove
        box.deleteLater()
        return agreed

    def do_uninstall(self):
        pkg = self.current()[0]
        if installed_version(pkg) is None:
            self.log(_f("{pkg} is not installed", pkg=pkg))
            return
        self.set_status(_f("Removing {pkg} ...", pkg=pkg))
        if self.execute(["pacman", "-Rns", "--noconfirm", pkg], as_root=True):
            raise RuntimeError(_("pacman -R failed"))
        self.log(_("removed. Browser profiles in ~/.config/BraveSoftware are untouched."))


HELP = """\
usage: brave-aur-installer [options]

  --lang de             open the window in German, whatever the locale says
  --version             print the version and exit
  --check-translations  check that every text has a German string,
                        exit 1 when one is missing
  --self-test           build the window without showing it,
                        exit 1 when a widget is missing
  --help                print these options and exit
"""


def main():
    if "--help" in sys.argv:
        print(HELP)
        return 0
    if "--check-translations" in sys.argv:
        problems = check_translations()
        for kind, text in problems:
            print(f"{kind}: {text}", file=sys.stderr)
        if problems:
            print(
                f"translation check FAILED: {len(problems)} problem(s); "
                "fix the table in TRANSLATIONS before releasing",
                file=sys.stderr,
            )
            return 1
        print(f"translation check OK: every string has a {APP_LANGUAGE or 'de'} text"
              if APP_LANGUAGE else
              "translation check OK: the de table matches the source")
        return 0
    if "--version" in sys.argv:
        print(f"{APP_NAME} {APP_VERSION}")
        return 0
    self_test = "--self-test" in sys.argv
    if self_test:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    args = [arg for arg in strip_language_args(sys.argv) if arg != "--self-test"]
    app = QApplication(args or ["brave-aur-installer-qt"])
    window = MainWindow()

    if self_test:
        missing = [
            name
            for name in (
                "channel_box",
                "custom_entry",
                "add_btn",
                "forget_btn",
                "status_label",
                "install_btn",
                "remove_btn",
                "cancel_btn",
                "about_btn",
                "log_view",
                "done_label",
            )
            if getattr(window, name, None) is None
        ]
        if missing:
            print("self-test FAILED: never built " + ", ".join(missing), file=sys.stderr)
            return 1
        if window.channel_box.count() != len(window.channel_entries()):
            print("self-test FAILED: channel combo is out of sync", file=sys.stderr)
            return 1
        print("self-test OK: window, channel combo and custom-package row built")
        return 0

    server = serve_single_instance(window)
    if server is None:
        # Another copy is running: ask it to show itself, then leave quietly.
        raise_running_instance()
        print("brave-aur-installer is already running; raised its window")
        return 0
    window.server = server  # keep the socket alive for the window's lifetime

    window.show()
    window.check_package(window.current()[0])
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
