#!/usr/bin/env bash
# Run the required catalog and vendor checks.
# With no argument, run both and report both results even if the first fails.
# GitHub jobs pass catalogs or vendor so each job still fails only on its own check.
set -u

root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root"

usage() {
  echo "usage: bash scripts/check.sh [catalogs|vendor]" >&2
}

install_missing() {
  local missing=() cmd
  local needed=(python3)
  if [ "$part" != catalogs ]; then
    needed+=(git tar)
  fi
  for cmd in "${needed[@]}"; do
    command -v "$cmd" >/dev/null 2>&1 || missing+=("$cmd")
  done
  if [ "${#missing[@]}" -eq 0 ]; then
    return 0
  fi
  if ! command -v apt-get >/dev/null 2>&1; then
    echo "missing: ${missing[*]}" >&2
    return 1
  fi
  if [ "$(id -u)" -eq 0 ]; then
    apt-get update -qq && apt-get install -y -qq "${missing[@]}"
  elif command -v sudo >/dev/null 2>&1; then
    sudo apt-get update -qq && sudo apt-get install -y -qq "${missing[@]}"
  else
    echo "missing: ${missing[*]}" >&2
    return 1
  fi
}

run_check() {
  local name="$1"
  shift
  echo "== $name =="
  if "$@"; then
    echo "$name: pass"
    return 0
  fi
  echo "$name: fail" >&2
  return 1
}

if [ "$#" -gt 1 ]; then
  usage
  exit 2
fi

part="${1:-all}"
case "$part" in
  catalogs|vendor|all) ;;
  *)
    usage
    exit 2
    ;;
esac

install_missing || exit 1

failed=0
case "$part" in
  catalogs)
    run_check catalogs python3 tests/catalogs.py || failed=1
    ;;
  vendor)
    run_check vendor bash tests/vendor.sh || failed=1
    ;;
  all)
    run_check catalogs python3 tests/catalogs.py || failed=1
    run_check vendor bash tests/vendor.sh || failed=1
    ;;
esac
exit "$failed"
