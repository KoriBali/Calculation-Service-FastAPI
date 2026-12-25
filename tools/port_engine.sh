#!/usr/bin/env bash
# Port the whole python_calc engine and its tests into calculation_service.
#
# Usage: tools/port_engine.sh   (run from the repo root)
#
# Copies every file of BasicFunction.py, domain/, calculation/,
# application/calculation_service.py and tests/ from commit $PYTHON_CALC_REF.
# application/output/ (report mapping for the legacy PDF) is not ported: the
# API builds its own response in app/<feature>/mappers.py. Its tests
# (test_standard_output.py, test_opening_part_output_mapping.py,
# test_standard_3_equations.py) are skipped for the same reason. The exception is
# application/output/equations.py, the d_st 3 moment equation notation, which
# needs no other output module. Also skipped is the test of python_calc's root example script
# standard_3_backend_simulation.py, which is not ported either.
#
# This service needs a few engine additions that python_calc does not have. They
# live in tools/engine_additions.patch and are applied on top of the port. The
# port is built in a temporary folder and copied into the repo only when the
# patch applies, so a conflict leaves the repo untouched.
#
# PREVIEW=1 prints what the port would change as a diff, and changes nothing.
# SKIP_ADDITIONS=1 ports python_calc without the patch, to resolve a conflict
# (steps in README, "Port ulang engine").
set -euo pipefail

ref="${PYTHON_CALC_REF:-f247ef0}"
python_calc="${PYTHON_CALC:-../python_calc_v3}"
here="$(cd "$(dirname "$0")" && pwd)"
export PYTHON_CALC_REF="$ref" PYTHON_CALC="$python_calc"
additions="$here/engine_additions.patch"

staging="$(mktemp -d)"
trap 'rm -rf "$staging"' EXIT

preview="${PREVIEW:-0}"
# In a preview, stdout carries only the diff.
if [ "$preview" = 1 ]; then exec 3>&1 1>/dev/null; fi

"$here/port.sh" BasicFunction.py "$staging/app/engine/basic_function.py"
"$here/port.sh" application/calculation_service.py "$staging/app/engine/calculation_service.py"
"$here/port.sh" application/output/equations.py "$staging/app/engine/equations.py"

git -C "$python_calc" ls-tree -r --name-only "$ref" -- domain calculation tests \
  | grep '\.py$' \
  | grep -v -e '^tests/__init__\.py$' -e '^tests/test_standard_output\.py$' \
      -e '^tests/test_opening_part_output_mapping\.py$' \
      -e '^tests/test_standard_3_equations\.py$' \
      -e '^tests/test_standard_3_backend_simulation\.py$' \
  | while read -r src; do
      case "$src" in
        tests/*) dst="tests/engine/${src#tests/}" ;;
        *) dst="app/engine/$src" ;;
      esac
      "$here/port.sh" "$src" "$staging/$dst"
    done

if [ "${SKIP_ADDITIONS:-0}" = 1 ]; then
  echo "skipped $additions: the engine additions are NOT in this port" >&2
else
  # Own repository, so git apply resolves paths against the staging folder.
  git init -q "$staging"
  if ! git -C "$staging" apply "$additions"; then
    echo "error: $additions does not apply to python_calc $ref." >&2
    echo "Nothing was changed. See README, \"Port ulang engine\"." >&2
    exit 1
  fi
  echo "applied $additions"
fi

if [ "$preview" = 1 ]; then
  exec 1>&3
  changed=0
  while read -r file; do
    current="$file"
    [ -f "$file" ] || current=/dev/null
    # -I: the commit label changes in every file on each port, so skip it.
    status=0
    diff -u -I '^Ported from python_calc ' --label "a/$file" --label "b/$file" \
      "$current" "$staging/$file" || status=$?
    [ "$status" -le 1 ] || exit "$status"
    changed=$((changed + status))
  done < <(cd "$staging" && find app tests -name '*.py' | sort)

  # The port never deletes files, so list those python_calc no longer has.
  while read -r file; do
    [ -f "$staging/$file" ] || echo "not in python_calc $ref, would be kept: $file" >&2
  done < <(find app/engine tests/engine -name '*.py' ! -path app/engine/__init__.py | sort)

  echo "preview of python_calc $ref: $changed file(s) would change, nothing was written" >&2
  exit 0
fi

cp -R "$staging/app" "$staging/tests" .
