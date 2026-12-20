#!/usr/bin/env bash
# Shared validation gate for pull requests, pushes and the scheduled holiday
# data synchronization. CI and local runs call this same script.
#
# Usage:
#   PYTHON=/abs/venv/bin/python bash .github/actions/validate/check.sh
#   PYTHON=/abs/venv/bin/python bash .github/actions/validate/check.sh --current-year 2026
#   PYTHON=/abs/venv/bin/python bash .github/actions/validate/check.sh --print-generator-deps
#
# PYTHON is the tooling venv interpreter; its bin directory goes first on PATH,
# so ruff, basedpyright and pytest come from that venv. Optional: UV, FVM.
# Stops at the first failing step with that step's status, writes the step
# table (and the failure's diagnostics) to $GITHUB_STEP_SUMMARY when set, and
# fails if validation changed the working tree or the index.

set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd -P)"
GENERATOR=tool/sync_holidays.py

die() {
  printf 'check.sh: %s\n' "$1" >&2
  exit "${2:-2}"
}

# The generator's PEP 723 dependencies, one per line: the single source of the
# generator pins (CI installs from this output; require_generator_pins checks it).
print_generator_deps() {
  "$PYTHON" -I - "$ROOT/$GENERATOR" <<'PY'
import re, sys, tomllib

REGEX = r"(?m)^# /// (?P<type>[a-zA-Z0-9-]+)$\s(?P<content>(^#(| .*)$\s)+)^# ///$"
text = open(sys.argv[1], encoding="utf-8").read()
blocks = [m for m in re.finditer(REGEX, text) if m.group("type") == "script"]
if len(blocks) != 1:
    sys.exit(f"expected exactly one PEP 723 script block, found {len(blocks)}")
content = "".join(
    line[2:] if line.startswith("# ") else line[1:]
    for line in blocks[0].group("content").splitlines(keepends=True)
)
deps = tomllib.loads(content).get("dependencies", [])
if not deps:
    sys.exit("PEP 723 script block declares no dependencies")
print("\n".join(deps))
PY
}

# Fail unless every generator dependency is an exact pin the venv has.
require_generator_pins() {
  local deps
  deps="$(print_generator_deps)"
  "$PYTHON" -I - "$deps" <<'PY'
import importlib.metadata as metadata, re, sys

failures = []
for requirement in sys.argv[1].splitlines():
    match = re.fullmatch(r"\s*([A-Za-z0-9_.-]+)\s*==\s*([^\s;,]+)\s*", requirement)
    if not match:
        failures.append(f"{requirement}: not an exact '==' pin")
        continue
    name, wanted = match.groups()
    try:
        found = metadata.version(name)
    except metadata.PackageNotFoundError:
        failures.append(f"{name}: not installed (wanted {wanted})")
        continue
    if found != wanted:
        failures.append(f"{name}: installed {found}, PEP 723 pins {wanted}")
    else:
        print(f"{name}=={found}")
if failures:
    sys.exit("\n".join(failures))
PY
}

# The candidate's files, NUL-separated into $1: tracked (as on disk) plus
# untracked, non-ignored paths that exist, without the top-level local-only
# directories. Read-only: lists the index and the work tree, writes no objects.
list_candidate_files() {
  local out="$1" all="$CHECK_TMP/ls-files" path count=0
  [[ "$(git rev-parse --show-toplevel)" -ef "$ROOT" ]] || die "repository root differs from $ROOT" 1
  git ls-files -z --cached --others --exclude-standard >"$all"
  : >"$out"
  while IFS= read -r -d '' path; do
    case "$path" in .omo/* | .venv/* | .fvm/*) continue ;; esac # top-level local-only dirs
    [[ -e "$path" || -L "$path" ]] || continue
    printf '%s\0' "$path" >>"$out"
    count=$((count + 1))
  done <"$all"
  ((count > 0)) || die "no candidate files found" 1
}

# Content-sensitive, read-only snapshot of the candidate into $1: one line per
# candidate file (path, type, executable bit, SHA-256 of its bytes or of its
# link target), then the SHA-256 of the real index listing (staged modes,
# blob ids and paths). Never runs git add, write-tree or hash-object -w.
snapshot_tree() {
  local out="$1" list="$CHECK_TMP/snapshot.files" stage="$CHECK_TMP/snapshot.stage"
  list_candidate_files "$list"
  git ls-files --stage -z >"$stage"
  "$PYTHON" -I - "$list" "$stage" "$out" <<'PY'
import hashlib, json, os, stat, sys

list_path, stage_path, out_path = sys.argv[1:4]
with open(list_path, "rb") as f:
    paths = [p for p in f.read().split(b"\0") if p]
lines = []
for raw in sorted(paths):
    st = os.lstat(raw)
    digest = hashlib.sha256()
    if stat.S_ISLNK(st.st_mode):
        kind, digest = "link", hashlib.sha256(os.readlink(raw))
    elif stat.S_ISREG(st.st_mode):
        kind = "file"
        with open(raw, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                digest.update(chunk)
    elif stat.S_ISDIR(st.st_mode):
        kind = "gitlink"  # a submodule path: its own checkout is not hashed
    else:
        sys.exit(f"unsupported file type: {os.fsdecode(raw)!r}")
    executable = "x" if kind == "file" and st.st_mode & 0o111 else "-"
    lines.append(json.dumps([os.fsdecode(raw), kind, executable, digest.hexdigest()]))
with open(stage_path, "rb") as f:
    lines.append(json.dumps(["(index)", "stage", "-", hashlib.sha256(f.read()).hexdigest()]))
with open(out_path, "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
print(f"snapshot: {len(lines) - 1} candidate files and the index")
PY
}

require_unchanged_tree() {
  local before="$CHECK_TMP/snapshot.before" after="$CHECK_TMP/snapshot.after"
  snapshot_tree "$after"
  if ! cmp -s "$before" "$after"; then
    echo "validation changed the working tree or the index (- before, + after):" >&2
    diff "$before" "$after" | grep -E '^[<>]' | sed 's/^</-/; s/^>/+/' >&2 || true
    return 1
  fi
  echo "working tree, untracked files and index unchanged"
}

# Hand-written Dart: every lib file except generated output, plus test/ and example/.
format_dart() {
  local list="$CHECK_TMP/dart-sources" path sources=(test example)
  find lib -name '*.dart' ! -path 'lib/src/generated/*' -print0 >"$list"
  while IFS= read -r -d '' path; do sources+=("$path"); done <"$list"
  ((${#sources[@]} > 2)) || die "no hand-written Dart sources under lib" 1
  "$FVM" dart format --output=none --set-exit-if-changed "${sources[@]}"
}

# Copy the candidate's deliverables (tracked files as on disk plus untracked,
# non-ignored files; deleted files are absent) into a fresh tree without .git,
# so publish --dry-run checks the candidate, not HEAD or the dirty git state.
# .pubignore files are copied and still apply.
stage_package_tree() {
  local destination="$1" list="$CHECK_TMP/package-files" count
  list_candidate_files "$list"
  count="$(tr -cd '\0' <"$list" | wc -c | tr -d ' ')"
  mkdir "$destination"
  tar --null -T "$list" -cf - | tar -C "$destination" -xf -
  [[ ! -e "$destination/.git" ]] || die "staged package tree contains .git" 1
  printf 'Staged %d candidate files in %s\n' "$count" "$destination"
}

validate_package() {
  stage_package_tree "$CHECK_TMP/package"
  # Run from the repository root so FVM resolves this checkout's .fvmrc.
  "$FVM" flutter pub publish --dry-run --directory "$CHECK_TMP/package"
}

in_example() { (cd example && "$@"); }

summary() {
  if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then printf '%s\n' "$@" >>"$GITHUB_STEP_SUMMARY"; fi
}

STEP_ROWS=""

# run_step NAME COMMAND...: errexit and pipefail are re-enabled inside the
# step's subshell, so a failing command inside a shell function ends the step
# with its status; tee's own status counts too.
run_step() {
  local name="$1" log="$CHECK_TMP/step.log" status lines
  shift
  printf '==> %s\n' "$name"
  if [[ -n "${GITHUB_ACTIONS:-}" ]]; then printf '::group::%s\n' "$name"; fi
  set +e
  (set -euo pipefail; "$@") 2>&1 | tee "$log"
  local codes=("${PIPESTATUS[@]}")
  set -e
  status="${codes[0]}"
  ((status != 0)) || status="${codes[1]}"
  if [[ -n "${GITHUB_ACTIONS:-}" ]]; then printf '::endgroup::\n'; fi
  if ((status == 0)); then
    STEP_ROWS+="| $name | passed |"$'\n'
    return 0
  fi
  STEP_ROWS+="| $name | FAILED ($status) |"$'\n'
  printf 'FAILED: %s (exit %d)\n' "$name" "$status" >&2
  if [[ -n "${GITHUB_ACTIONS:-}" ]]; then
    printf '::error title=Holiday validation failed::%s (exit %d)\n' "$name" "$status"
  fi
  # Generator diagnostics name the file, country, date, translation or review
  # difference; other tools get the log tail.
  # (Summary text only: the step has already failed and its status is kept.)
  lines="$(grep -E '^(outdated|unresolved|invalid input|pending review):' "$log" | head -n 200 || true)"
  [[ -n "$lines" ]] || lines="$(tail -n 80 "$log")"
  write_summary "" "### Failure: $name" "" '```text' "$lines" '```'
  exit "$status"
}

write_summary() {
  summary "## Holiday data validation" "" \
    "Current year: \`${CURRENT_YEAR:-from api/countries.json}\`" "" \
    "| Step | Result |" "| --- | --- |" "${STEP_ROWS%$'\n'}" "$@"
}

main() {
  local mode=check year=""
  while (($#)); do
    case "$1" in
      --current-year)
        (($# >= 2)) || die "--current-year needs a value"
        year="$2"
        shift 2
        ;;
      --current-year=*) year="${1#*=}" && shift ;;
      --print-generator-deps) mode=deps && shift ;;
      -h | --help) sed -n '5,8p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//' && return 0 ;;
      *) die "unknown argument: $1" ;;
    esac
  done
  [[ -z "$year" || "$year" =~ ^[0-9]{4}$ ]] || die "--current-year must be a four-digit year, got: $year"
  readonly CURRENT_YEAR="$year"
  [[ -n "${PYTHON:-}" ]] || die "set PYTHON to the tooling venv interpreter"
  [[ -x "$PYTHON" ]] || die "PYTHON is not executable: $PYTHON"
  if [[ "$mode" == deps ]]; then
    print_generator_deps
    return
  fi

  UV="${UV:-uv}"
  FVM="${FVM:-fvm}"
  local venv_bin tool
  venv_bin="$(cd -- "$(dirname -- "$PYTHON")" && pwd -P)"
  export PATH="$venv_bin:$PATH"
  for tool in ruff basedpyright pytest; do
    [[ -x "$venv_bin/$tool" ]] || die "$tool is missing from $venv_bin" 1
  done
  for tool in "$UV" "$FVM" node git tar; do
    command -v "$tool" >/dev/null || die "required command not found: $tool" 1
  done

  CHECK_TMP="$(mktemp -d "${RUNNER_TEMP:-${TMPDIR:-/tmp}}/holiday-check.XXXXXX")"
  readonly CHECK_TMP
  trap 'rm -rf -- "$CHECK_TMP"' EXIT
  cd "$ROOT"

  local year_args=()
  [[ -z "$CURRENT_YEAR" ]] || year_args=(--current-year "$CURRENT_YEAR")

  run_step "Snapshot working tree" snapshot_tree "$CHECK_TMP/snapshot.before"
  run_step "Generator venv matches PEP 723 pins" require_generator_pins
  run_step "Generated data check (venv)" \
    "$PYTHON" "$GENERATOR" --check ${year_args[@]+"${year_args[@]}"}
  run_step "Generated data check (uv, PEP 723)" \
    "$UV" run --no-project "$GENERATOR" --check ${year_args[@]+"${year_args[@]}"}
  run_step "ruff check" ruff check --no-cache tool
  run_step "ruff format --check" ruff format --check --no-cache tool
  run_step "basedpyright" basedpyright --pythonpath "$PYTHON" tool
  run_step "pytest" "$PYTHON" -m pytest -q -p no:cacheprovider tool/tests
  run_step "flutter pub get (package)" "$FVM" flutter pub get --enforce-lockfile
  run_step "flutter pub get (example)" \
    "$FVM" flutter pub get --enforce-lockfile --directory example
  run_step "dart format (hand-written lib, test, example)" format_dart
  run_step "flutter analyze (package)" "$FVM" flutter analyze --no-pub
  run_step "flutter test (package)" "$FVM" flutter test --no-pub
  run_step "flutter analyze (example)" in_example "$FVM" flutter analyze --no-pub
  run_step "flutter test (example)" in_example "$FVM" flutter test --no-pub
  run_step "pub publish --dry-run (clean candidate tree)" validate_package
  run_step "Validation left the working tree unchanged" require_unchanged_tree

  write_summary
  printf 'All holiday validation steps passed%s.\n' "${CURRENT_YEAR:+ for $CURRENT_YEAR}"
}

# Sourcing defines the functions only (used to exercise single stages in tests).
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  main "$@"
fi
