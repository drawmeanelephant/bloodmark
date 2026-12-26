#!/bin/sh
# Run the pinned host gate against tracked bytes, never the host worktree.
set -u
host=${BORIS_BLOOD_REPO:-"$HOME/dev/boris-blood"}
revision=643ac976799cb9a1086f6725368b762c82aa4ac6
blood=${BLOOD:-blood}
tmp=$(mktemp -d "${TMPDIR:-/tmp}/bloodmark-host.XXXXXXXX") || exit 1
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
mkdir -p "$tmp/source" "$tmp/home" "$tmp/out"
if ! git -C "$host" cat-file -e "$revision^{commit}"; then
  echo "Pinned commit not found in $host" >&2
  exit 1
fi
if ! git -C "$host" archive -o "$tmp/source.tar" "$revision" || ! tar -xf "$tmp/source.tar" -C "$tmp/source"; then
  echo 'Export failed' >&2
  exit 1
fi
version=$("$blood" --version) || exit 1
printf 'Revision: %s\nBlood: %s\n' "$revision" "$version"
case "$version" in
  'blood 0.0.21 '*) ;;
  *) echo 'Expected Blood 0.0.21' >&2; exit 1 ;;
esac
export HOME="$tmp/home" BLOOD_NO_VERDICT_CACHE=1
cd "$tmp/source" || exit 1
printf '\n=== blood pkg fetch ===\n'
if ! "$blood" pkg fetch; then
  echo 'Dependency fetch failed; gate cannot run.' >&2
  exit 1
fi
failed=0
for check in check test lint; do
  printf '\n=== blood %s ===\n' "$check"
  if "$blood" "$check"; then status=0; else status=$?; failed=1; fi
  printf '=== blood %s exit: %s ===\n' "$check" "$status"
done
printf '\n=== blood build boris.main ===\n'
if "$blood" build boris.main -o "$tmp/out/boris-blood"; then status=0; else status=$?; failed=1; fi
printf '=== blood build exit: %s ===\n' "$status"
exit "$failed"
