#!/bin/bash
# Build the standalone artemevOS installer. Optional argument: an offline frzr image.
set -euo pipefail
[ "$EUID" -eq 0 ] || { echo "must run as root" >&2; exit 1; }
cd "$(dirname "$(realpath "$0")")"
# shellcheck source=installer.conf
source ./installer.conf
OUTPUT_DIR=${OUTPUT_DIR:-$PWD/output}
BUNDLE=${1:-}
if [ -n "$BUNDLE" ]; then
    [ -f "$BUNDLE" ] && [[ "$BUNDLE" == *.img.tar.xz ]] || {
        echo "Expected an existing .img.tar.xz frzr image: $BUNDLE" >&2; exit 1;
    }
    BUNDLE=$(realpath "$BUNDLE")
fi
work=$(mktemp -d /tmp/artemevos-iso.XXXXXX)
trap 'rm -rf "$work"' EXIT
profile=$work/profile

# Build just the two installer tools; no checkout or build of the OS is needed.
chown -R build:build pkgs
for dir in pkgs/*/; do
    su build -c "cd '/workdir/${dir}' && PKGDEST=/workdir/pkgs makepkg --noconfirm --nodeps --cleanbuild --force"
done
repo=$work/repo
mkdir -p "$repo"
cp pkgs/*.pkg.tar.zst "$repo/"
repo-add "$repo/artemevos.db.tar.gz" "$repo"/*.pkg.tar.zst

cp -a /usr/share/archiso/configs/releng "$profile"
cp -a artemevos/airootfs/. "$profile/airootfs/"
grep -v '^#' artemevos/packages.x86_64 >> "$profile/packages.x86_64"
rm -f "$profile/airootfs/etc/systemd/system/multi-user.target.wants/systemd-networkd.service"
# releng also enables iwd directly; NetworkManager owns its lifecycle here.
rm -f "$profile/airootfs/etc/systemd/system/multi-user.target.wants/iwd.service"
cat >> "$profile/pacman.conf" <<CONF

[artemevos]
SigLevel = Optional TrustAll
Server = file://$repo
CONF

mkdir -p "$profile/airootfs/etc"
{
    printf 'OS_NAME=%q\n' "$OS_NAME"
    printf 'IMAGE_REPO=%q\n' "$IMAGE_REPO"
    printf 'DEFAULT_CHANNEL=%q\n' "$DEFAULT_CHANNEL"
    printf 'USERNAME=%q\n' "$USERNAME"
} > "$profile/airootfs/etc/artemevos-installer.conf"

if [ -f tests/authorized_keys ]; then
    install -Dm600 tests/authorized_keys "$profile/airootfs/root/authorized_keys"
fi
if [ -n "$BUNDLE" ]; then
    mkdir -p "$profile/airootfs/opt/artemevos/image"
    cp "$BUNDLE" "$profile/airootfs/opt/artemevos/image/"
fi

sed -i \
    -e "s/^iso_name=.*/iso_name=\"${SYSTEM_NAME}\"/" \
    -e 's/^iso_label=.*/iso_label="ARTEMEVOS"/' \
    -e "s/^iso_publisher=.*/iso_publisher=\"${OS_NAME}\"/" \
    -e "s/^iso_application=.*/iso_application=\"${OS_NAME} Installer\"/" \
    "$profile/profiledef.sh"
cat >> "$profile/profiledef.sh" <<'CONF'
bootmodes=('uefi.systemd-boot')
file_permissions+=(
    ["/root/install.sh"]="0:0:755"
    ["/usr/lib/artemevos-installer/oras"]="0:0:755"
)
CONF
bash -n "$profile/profiledef.sh"
for f in "$profile"/efiboot/loader/entries/*.conf; do
    sed -i -e 's/^title.*Arch Linux.*/title   artemevOS Installer/' \
        -e '/^options/ s/$/ copytoram=n/' "$f"
done
sed -i 's/^timeout.*/timeout 3/' "$profile/efiboot/loader/loader.conf"

# Read the profile with the same associative-array type mkarchiso provides.
# archiso uses the native architecture; this builder and its tools are x86_64.
iso_file=$(
    declare -A file_permissions
    # shellcheck disable=SC1090
    source "$profile/profiledef.sh"
    printf '%s-%s-%s.iso' "$iso_name" "$iso_version" "$(uname -m)"
)
mkdir -p "$OUTPUT_DIR"
mkarchiso -v -w "$work/work" -o "$OUTPUT_DIR" "$profile"
test -f "$OUTPUT_DIR/$iso_file"
( cd "$OUTPUT_DIR" && sha256sum "$iso_file" > "$iso_file.sha256" )
if [ -n "${GITHUB_OUTPUT:-}" ]; then
    printf 'iso_file=%s\n' "$iso_file" >> "$GITHUB_OUTPUT"
fi
echo "Built $OUTPUT_DIR/$iso_file"
