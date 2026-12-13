# Changelog

All notable changes to this project are documented in this file. The format
follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the
project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.1.6] - 2026-12-13

### Added

- `--help` prints the options and exits with 0, so they can be found without
  reading the script.

### Changed

- The usage line names the installed command, `brave-aur-installer`, not the
  source file. The README's Options part lists the same options in the same
  order as `--help`.

## [1.1.5] - 2026-12-10

### Added

- Uninstalling asks first: a warning box names the package and says that
  `/etc` stays while `~/.config/BraveSoftware` is removed with the package.
  „Entfernen“ starts the job, „Abbrechen“ is the default and writes
  „Deinstallation abgebrochen“ to the log.
- Long jobs can be stopped: „Abbrechen“ is shown while a job runs and ends the
  whole process group. A finished or stopped job says so under the log.
- Closing the window during a job asks „Läuft noch“, with „Weiterlaufen lassen“
  as the default, so a running job is not lost by accident.

### Changed

- A rejected root password is now detected from the exit code of the
  authentication step, not from English text in the output. The message stays
  German when the system speaks another language, and `pacman` output keeps the
  system language.
- The password is only re-checked when a command fails, so a correct password
  with a failing command keeps the cached password.

### Fixed

- The `[1.1.2]` changelog link pointed at a tag that does not exist. It now
  points at the commit that carries the work.

## [1.1.4] - 2026-11-30

### Changed

- The terminal follows the output as it arrives, so the pane always shows the
  step that is running instead of staying at the top of the transcript.
- A job that ends says so under the log — "Fertig. Das Fenster kann jetzt
  geschlossen werden." — and the note stays until the next job starts.

## [1.1.3] - 2026-11-30

### Added

- `translate/build.sh`, a release gate that fails when an English string has no
  German entry, when a German entry is no longer used, or when an entry's
  placeholders differ from its English original. `PKGBUILD`'s `check()` runs the
  same test, so `makepkg` refuses to package a drifted catalog.

## [1.1.2] - 2026-11-30

No 1.1.2 package or tag was published: the entry links to its commit, and the
work shipped in 1.1.3.

### Changed

- German wording polished as a native speaker would: "Erstellen" instead of
  "Bauen" for builds, "im AUR ist … verfügbar" instead of "das AUR hat …",
  "Aktualisierungsprüfung" instead of the anglicism, impersonal log lines
  ("PKGBUILD wird entpackt", "{url} wird heruntergeladen"), "eines von beiden",
  and the remaining telegraphic imperatives turned into statements.
- The desktop entry carries German `Name`, `GenericName` and `Comment`, so the
  application menu shows "Brave aus dem AUR" (package revision 2).

## [1.1.1] - 2026-11-30

### Changed

- The German wording now follows KDE's German translation conventions: the
  polite "Sie" register and impersonal status messages instead of instructions
  addressed to the user, „…“ quotation marks, ellipses attached to the word,
  and "Authentifizieren" on the password dialog's button to match Plasma's own
  polkit terminology.

## [1.1.0] - 2026-11-30

### Added

- A German interface: labels, buttons, status lines, log messages and dialogs
  are translated, picked from the system locale (`de`), overridable with
  `--lang de` / `--lang en`, with English as the fallback.

## [1.0.0] - 2026-11-30

### Added

- A single-file PyQt6 window that downloads the AUR snapshot, installs missing
  dependencies, runs `makepkg` as the user and installs the built package with
  `pacman -U`, so no AUR helper is needed.
- Built-in channels for Brave stable, beta and nightly (`brave-bin`,
  `brave-beta-bin`, `brave-nightly-bin`), with the newest AUR version shown and
  an *Update to …* button when it differs from what is installed.
- Custom AUR packages by name: validated, checked against the AUR, de-duplicated
  and remembered in `~/.config/brave-aur-installer/packages.json`.
- Root escalation through `pkexec` when a polkit agent answers, falling back to
  `sudo` with an in-window password dialog; the password is cached for the job
  only, so the second `pacman` step does not ask again.
- Uninstall and rebuild from the same window, and a terminal pane showing every
  command and its output.
- Single-instance behaviour: a second launch raises the window that is already
  open, and a socket left behind by a crash is reclaimed.
- Background AUR and `pacman -Q` checks, so the window opens and repaints
  without waiting on the network or a subprocess.
- An About box showing the version and linking this repository, plus
  `--version` on the command line.
- `PKGBUILD`, `.SRCINFO` and a desktop entry, packaged as
  `brave-aur-installer-1.0.0-1-any.pkg.tar.zst`.

[1.1.6]: https://github.com/kimodelle/brave-aur-installer/releases/tag/v1.1.6
[1.1.5]: https://github.com/kimodelle/brave-aur-installer/releases/tag/v1.1.5
[1.1.4]: https://github.com/kimodelle/brave-aur-installer/releases/tag/v1.1.4
[1.1.3]: https://github.com/kimodelle/brave-aur-installer/releases/tag/v1.1.3
[1.1.2]: https://github.com/kimodelle/brave-aur-installer/commit/7ccf80ddf1e4aaeed81d9135afb0353892e9cd30
[1.1.1]: https://github.com/kimodelle/brave-aur-installer/releases/tag/v1.1.1
[1.1.0]: https://github.com/kimodelle/brave-aur-installer/releases/tag/v1.1.0
[1.0.0]: https://github.com/kimodelle/brave-aur-installer/releases/tag/v1.0.0
