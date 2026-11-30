#!/bin/bash
# Install mac-contacts for the current user.
#
#   ./install.sh                  # installs under ~/.local
#   ./install.sh --prefix DIR     # installs under DIR
#   ./install.sh --uninstall [--prefix DIR]
#
# Layout:  PREFIX/share/mac-contacts/{bin/mac-contacts,src/contacts.applescript}
#          PREFIX/bin/mac-contacts -> ../share/mac-contacts/bin/mac-contacts
# Re-running replaces the installed copy. Nothing outside PREFIX is touched,
# and Contacts is never accessed.

set -eu

usage() { sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'; }

prefix=$HOME/.local
uninstall=0
while [ $# -gt 0 ]; do
	case $1 in
	--prefix) [ $# -ge 2 ] || { echo "install.sh: --prefix needs a directory" >&2; exit 2; }; prefix=$2; shift 2 ;;
	--prefix=*) prefix=${1#*=}; shift ;;
	--uninstall) uninstall=1; shift ;;
	-h | --help) usage; exit 0 ;;
	*) echo "install.sh: unknown argument: $1" >&2; exit 2 ;;
	esac
done
[ -n "$prefix" ] || { echo "install.sh: empty --prefix" >&2; exit 2; }
case $prefix in /*) ;; *) prefix=$(pwd)/$prefix ;; esac

src_root=$(cd "$(dirname "$0")" && pwd)
share=$prefix/share/mac-contacts
link=$prefix/bin/mac-contacts
target=../share/mac-contacts/bin/mac-contacts

if [ "$uninstall" -eq 1 ]; then
	if [ -L "$link" ] && [ "$(readlink "$link")" = "$target" ]; then rm -f "$link"; fi
	rm -rf "$share"
	echo "Removed mac-contacts from $prefix"
	exit 0
fi

for f in bin/mac-contacts src/contacts.applescript; do
	[ -f "$src_root/$f" ] || { echo "install.sh: missing $src_root/$f" >&2; exit 1; }
done
if [ -e "$link" ] || [ -L "$link" ]; then
	if ! { [ -L "$link" ] && [ "$(readlink "$link")" = "$target" ]; }; then
		echo "install.sh: $link exists and was not created by this installer; remove it first" >&2
		exit 1
	fi
fi

# Verify the AppleScript compiles before replacing a working install.
check=$(mktemp -d "${TMPDIR:-/tmp}/mac-contacts-install.XXXXXX")
trap 'rm -rf "$check"' EXIT
/usr/bin/osacompile -o "$check/contacts.scpt" "$src_root/src/contacts.applescript" ||
	{ echo "install.sh: src/contacts.applescript does not compile" >&2; exit 1; }

mkdir -p "$prefix/share" "$prefix/bin"
staging=$(mktemp -d "$prefix/share/.mac-contacts.XXXXXX")
mkdir -p "$staging/bin" "$staging/src"
cp "$src_root/bin/mac-contacts" "$staging/bin/mac-contacts"
cp "$src_root/src/contacts.applescript" "$staging/src/contacts.applescript"
chmod 755 "$staging" "$staging/bin" "$staging/src" "$staging/bin/mac-contacts"
chmod 644 "$staging/src/contacts.applescript"
rm -rf "$share"
mv "$staging" "$share"
ln -sfn "$target" "$link"

"$link" --version >/dev/null
echo "Installed $("$link" --version) to $share"
echo "Command: $link"
case ":$PATH:" in
*":$prefix/bin:"*) ;;
*) echo "Note: $prefix/bin is not on PATH. Add this to your shell profile:"
   echo "  export PATH=\"$prefix/bin:\$PATH\"" ;;
esac
