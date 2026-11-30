#!/bin/sh
# German catalog release gate.
#
# Fails, naming each offender, when
#   * an English string the source translates has no German entry,
#   * a German entry no longer matches anything in the source (a fuzzy leftover),
#   * an entry's placeholders differ from its English original.
#
# PKGBUILD's check() runs the same test, so a package cannot be built from a
# tree whose catalog has drifted from the source.
set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec python3 "$here/../brave-aur-installer-qt.py" --check-translations
