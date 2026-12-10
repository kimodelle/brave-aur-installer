# Development

The application is one file: `brave-aur-installer-qt.py`. Keep it that way — no
helper modules, no gettext catalogs, no split beyond the desktop entry.
`translate/build.sh` and `PKGBUILD` exist to check that file, not to extend it.

## Checks

```sh
# the window builds, in English and in German
QT_QPA_PLATFORM=offscreen python3 brave-aur-installer-qt.py --self-test
LANG=de_DE.UTF-8 QT_QPA_PLATFORM=offscreen python3 brave-aur-installer-qt.py --self-test

# the German table still matches the source
./translate/build.sh
```

`QT_QPA_PLATFORM=offscreen` builds the window without a display, so the test
works over SSH and in CI; without it a real window opens. `--self-test` exits
non-zero on failure.

`translate/build.sh` (which runs `--check-translations`) fails with one line per
offender and exit code 1 for each of:

- `missing:` an English string the source translates has no German entry — this
  is the case where English would silently ship;
- `stale:` a German entry the source no longer uses;
- `broken:` an entry whose `{placeholders}` differ from its English original.

Nothing needs rebuilding afterwards: the German text lives in the script.
`PKGBUILD`'s `check()` runs the same test, so `makepkg` aborts instead of
packaging a drifted table. `makepkg --nocheck` is the only way past it.

## Release steps

1. Bump `APP_VERSION` in the script and `pkgver` in `PKGBUILD` (`pkgrel` back to
   1); bump only `pkgrel` when nothing but packaging changed.
2. Refresh both checksums in `PKGBUILD` — the script's hash changes on every
   edit, the desktop file's only when the entry changes:

   ```sh
   sha=$(sha256sum brave-aur-installer-qt.py | awk '{print $1}')
   desk=$(sha256sum brave-aur-installer.desktop | awk '{print $1}')
   python3 - "$sha" "$desk" <<'PY'
   import re, sys
   text = open("PKGBUILD", encoding="utf-8").read()
   text = re.sub(r"(sha256sums=\(')[0-9a-f]{64}",
                 lambda m: m.group(1) + sys.argv[1], text, count=1)
   text = re.sub(r"(sha256sums=\('[0-9a-f]{64}'\s*\n\s*')[0-9a-f]{64}",
                 lambda m: m.group(1) + sys.argv[2], text, count=1)
   open("PKGBUILD", "w", encoding="utf-8").write(text)
   PY
   ```

3. Build, which also runs the translation gate:

   ```sh
   makepkg -f --noconfirm
   makepkg --printsrcinfo > .SRCINFO
   ```

4. Add a `CHANGELOG.md` entry with its release link reference, and update the
   package filename in the README's install example.
5. Commit, then push `main` (`git fetch` and merge first if the README was
   edited on GitHub in the meantime).
6. Tag and publish. Copy `.SRCINFO` aside: `gh` renames it to
   `default.SRCINFO` when uploaded under its own name.

   ```sh
   git tag v1.1.5
   git push origin v1.1.5
   cp .SRCINFO /tmp/SRCINFO
   gh release create v1.1.5 \
     brave-aur-installer-1.1.5-1-any.pkg.tar.zst PKGBUILD /tmp/SRCINFO \
     --title "1.1.5" --notes-file /tmp/notes.md
   ```

7. Check the published asset: download it again and compare
   `sha256sum` with the local build. Copying the finished package to
   `~/Documents` for the user is customary here.

## German style rules

Every user-facing string is written once in English in the source, and its
German goes into `TRANSLATIONS["de"]` under exactly that English text. English
is the fallback, so a forgotten key shows English — the gate exists to make that
impossible rather than to be noticed later.

- **Siezen, never duzen** — KDE's own style guide asks for the polite form.
- **Typographic punctuation**: „…“ for quotes, and the ellipsis `…` sits
  directly against the word — `Wird geprüft…`, not `Wird geprüft …`.
- **Plasma vocabulary**, not invented wording: *Aktualisierung* for an update,
  *Installieren*, *Authentifizieren* on the password button, *Authentifizierung
  erforderlich*, *Programmverwaltung* as a generic name.
- **Log lines are statements, not telegraphic imperatives** — `Paket wird
  geprüft…` rather than `Paket prüfen`.
- **Placeholders stay verbatim**: a translation takes the same `{pkg}` fields as
  its English original, and no more.
- **Product names are identity entries** (`"Brave Beta": "Brave Beta"`), so the
  gate can treat every other `missing:` as a real gap.
- The desktop entry carries its own translations — `Name[de]`, `GenericName[de]`,
  `Comment[de]` — written to the same rules, with the infinitive and no trailing
  period in `Comment`. Plasma shows them only when the desktop itself is German.
