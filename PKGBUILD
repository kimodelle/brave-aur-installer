# Maintainer: kimodelle <277880656+kimodelle@users.noreply.github.com>

pkgname=brave-aur-installer
pkgver=1.1.1
pkgrel=1
pkgdesc='Install Brave from the AUR without an AUR helper (Qt front-end)'
arch=('any')
url='https://github.com/kimodelle/brave-aur-installer'
license=('MIT')
depends=('python' 'python-pyqt6')
source=("brave-aur-installer-qt.py"
        "brave-aur-installer.desktop")
sha256sums=('59dc2e83a1b9bd89bd3b36fffbc3d9dbbf6e847b4e4caccf5d54d48571ad85db'
            '45de860b4008efc35fdb3cbea4e4372e2be07a4b9512f5cb1e652f2a538bc287')

package() {
  install -Dm755 "$srcdir/brave-aur-installer-qt.py" \
    "$pkgdir/usr/bin/brave-aur-installer"
  install -Dm644 "$srcdir/brave-aur-installer.desktop" \
    "$pkgdir/usr/share/applications/brave-aur-installer.desktop"
}
