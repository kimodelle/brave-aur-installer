# Brave from the AUR

I don't trust the AUR, I don't want any AUR helpers on my system. I still have packages I want from AUR, like Brave browser. Brave releases their browser on the AUR, I'm sure other trustworthy projects directly release Arch compatible packages on the AUR. In these cases the AUR can be handy. This is my solution to pull from the AUR and build automatically without installing an AUR helper or enabling the repository.

The application is primarily meant to Install Brave Browser from the AUR, but also accepts custom entries for the rare few AUR packages you need and think you can trust.

![Main window](screenshots/main-window.png)

It downloads the AUR snapshot, installs any missing build dependencies, runs
`makepkg` as you, and installs the built package with `pacman -U`. The two root
steps use `pkexec` when a polkit agent is running and fall back to `sudo` with a
password dialog in the window (Artix installs often have no polkit agent). The
password is kept in memory for that job only, so the second `pacman` step does
not ask again.

## Install

### The pacman package

Download `brave-aur-installer-<version>-any.pkg.tar.zst` from the
[releases page](https://github.com/kimodelle/brave-aur-installer/releases) and:

```sh
sudo pacman -U brave-aur-installer-1.1.5-1-any.pkg.tar.zst
brave-aur-installer
```

It also adds a *Brave from the AUR* entry to the application menu.

### From source

```sh
git clone https://github.com/kimodelle/brave-aur-installer
cd brave-aur-installer
makepkg -si
```

Or run it without installing anything:

```sh
python3 brave-aur-installer-qt.py
```

### Options

The window needs no options. These help with scripts and checks:

- `--lang de` opens the window in German, whatever the locale says.
- `--version` prints the version and exits.
- `--check-translations` checks that every text has a German string and exits
  with 1 when one is missing.
- `--self-test` builds the window without showing it and exits with 1 when a
  widget is missing.
- `--help` prints these options and exits.

Checks, release steps and the German style rules are in
[DEVELOPMENT.md](DEVELOPMENT.md).

## Features

- Brave stable, beta and nightly built in. Any other AUR package can be added by
  name: it is validated, checked against the AUR like a built-in channel, and
  remembered across runs in `~/.config/brave-aur-installer/packages.json`.
- One file, one window: no AUR helper, no daemon, no browser extension.
- Single instance: launching it again raises the window that is already open.
- Update, rebuild and uninstall from the same window.
- The terminal pane shows every command it runs and everything it says.

## Requirements

- `python-pyqt6`
- `base-devel` (`makepkg`, `fakeroot`)
- `sudo` or, preferably, `polkit` with an authentication agent such as
  `polkit-kde-agent`

## How it works

1. downloads `https://aur.archlinux.org/cgit/aur.git/snapshot/<pkg>.tar.gz`
2. installs missing dependencies: `pacman -S --needed --asdeps` (as root)
3. builds with `makepkg -f` (as you, never as root)
4. installs the built package: `pacman -U` (as root)

The three Brave channels come from the AUR as `brave-bin`, `brave-beta-bin` and
`brave-nightly-bin`; the window checks the
[AUR RPC](https://aur.archlinux.org/rpc) for the newest version of whatever is
selected and shows an *Update to …* button when it is newer than what you have.

## Screenshots

When the AUR has a newer version than the one installed, the button offers it:

![Update available](screenshots/update-available.png)

A job can be stopped while it runs:

![Job running, with the Cancel button](screenshots/job-running.png)

Uninstalling asks first:

![Uninstall confirmation](screenshots/uninstall-confirm.png)

Closing the window during a job asks as well:

![Close confirmation](screenshots/close-confirm.png)

![About window](screenshots/about.png)

## License

MIT. See [LICENSE](LICENSE).
