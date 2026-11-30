# Maintainer: kimodelle <277880656+kimodelle@users.noreply.github.com>

pkgname=brave-aur-installer
pkgver=1.1.3
pkgrel=1
pkgdesc='Install Brave from the AUR without an AUR helper (Qt front-end)'
arch=('any')
url='https://github.com/kimodelle/brave-aur-installer'
license=('MIT')
depends=('python' 'python-pyqt6')
source=("brave-aur-installer-qt.py"
        "brave-aur-installer.desktop")
sha256sums=('478d559c81839e99d04295a034b8eb283496d92e9c249a0ed072fcff249d92ab'
            '39071eb7cf59b02671c13ed13f504f652a78eb7d8cea1b8a5ee3fd5f19f42176')

check() {
  # The German catalog must match the source: no untranslated or stale strings.
  cd "$srcdir"
  python3 brave-aur-installer-qt.py --check-translations
}

package() {
  install -Dm755 "$srcdir/brave-aur-installer-qt.py" \
    "$pkgdir/usr/bin/brave-aur-installer"
  install -Dm644 "$srcdir/brave-aur-installer.desktop" \
    "$pkgdir/usr/share/applications/brave-aur-installer.desktop"
}
