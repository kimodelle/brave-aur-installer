# Maintainer: kimodelle <277880656+kimodelle@users.noreply.github.com>

pkgname=brave-aur-installer
pkgver=1.0.0
pkgrel=1
pkgdesc='Install Brave from the AUR without an AUR helper (Qt front-end)'
arch=('any')
url='https://github.com/kimodelle/brave-aur-installer'
license=('MIT')
depends=('python' 'python-pyqt6')
source=("brave-aur-installer-qt.py"
        "brave-aur-installer.desktop")
sha256sums=('2e1c74e7a9c725a550472d7b8dc1bc63a8ae4c4fccb7675d99c2864be69a2b44'
            '45de860b4008efc35fdb3cbea4e4372e2be07a4b9512f5cb1e652f2a538bc287')

package() {
  install -Dm755 "$srcdir/brave-aur-installer-qt.py" \
    "$pkgdir/usr/bin/brave-aur-installer"
  install -Dm644 "$srcdir/brave-aur-installer.desktop" \
    "$pkgdir/usr/share/applications/brave-aur-installer.desktop"
}
