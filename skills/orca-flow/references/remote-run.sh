#!/usr/bin/env bash
# Reusable thin wrapper: sync current local worktree -> isolated remote mirror -> run command quietly.
# Copy into a project (e.g. scripts/remote-run.sh) and adjust env activation as needed.
set -euo pipefail

HOST=""
PROJECT=""
SLUG=""
REMOTE_BASE="remote-ws"
GPU_ID=""
NPU_ID=""
TAIL_LINES=60
CLEANUP=0

usage() {
  cat <<'EOF'
Usage:
  remote-run.sh --host <ssh-host> [--project <name>] [--slug <worktree-slug>]
                [--gpu <ids> | --npu <ids>] [--tail <lines>] [--cleanup] -- <command...>

Examples:
  remote-run.sh --host compute.example.org --project sample-project --slug feat-od --npu 0 -- "pytest -q --maxfail=3 tests/test_od.py"
  remote-run.sh --host compute.example.org --project sample-project --slug feat-od --cleanup
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --host) HOST="$2"; shift 2 ;;
    --project) PROJECT="$2"; shift 2 ;;
    --slug) SLUG="$2"; shift 2 ;;
    --remote-base) REMOTE_BASE="$2"; shift 2 ;;
    --gpu) GPU_ID="$2"; shift 2 ;;
    --npu) NPU_ID="$2"; shift 2 ;;
    --tail) TAIL_LINES="$2"; shift 2 ;;
    --cleanup) CLEANUP=1; shift ;;
    -h|--help) usage; exit 0 ;;
    --) shift; break ;;
    *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if [[ -z "$HOST" ]]; then
  echo "ERROR: --host is required" >&2
  exit 2
fi

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
PROJECT="${PROJECT:-$(basename "$REPO_ROOT")}"
if [[ -z "$SLUG" ]]; then
  BRANCH="$(git rev-parse --abbrev-ref HEAD 2>/dev/null || basename "$PWD")"
  SLUG="$(printf '%s' "$BRANCH" | tr '/: ' '---')"
fi

REMOTE_DIR="~/${REMOTE_BASE}/${PROJECT}/${SLUG}"
REMOTE_LOG="/tmp/orca-remote-${PROJECT}-${SLUG}.log"
SSH_OPTS=(-o BatchMode=yes -o ControlMaster=no -o ControlPath=none -o ConnectTimeout=12 -o ServerAliveInterval=15 -o ServerAliveCountMax=3)

if [[ "$CLEANUP" -eq 1 ]]; then
  ssh "${SSH_OPTS[@]}" "$HOST" "rm -rf ${REMOTE_DIR} ${REMOTE_LOG}"
  echo "REMOTE_CLEANED host=${HOST} dir=${REMOTE_DIR}"
  exit 0
fi

if [[ $# -eq 0 ]]; then
  echo "ERROR: remote command is required after --" >&2
  exit 2
fi

CMD="$*"

# 1. Ensure isolated remote mirror directory exists
ssh "${SSH_OPTS[@]}" "$HOST" "mkdir -p ${REMOTE_DIR}"

# 2. One-way sync: local worktree -> remote mirror (exclude VCS, local envs, large caches)
rsync -az --delete \
  --exclude '.git' \
  --exclude '.venv' \
  --exclude 'venv' \
  --exclude 'node_modules' \
  --exclude '__pycache__' \
  --exclude '.pytest_cache' \
  --exclude '.mypy_cache' \
  --exclude '_scratch' \
  --exclude 'data' \
  --exclude 'models' \
  --exclude 'runs' \
  -e "ssh ${SSH_OPTS[*]}" \
  "${REPO_ROOT}/" "${HOST}:${REMOTE_DIR}/"

# 3. Build device env exports
ENV_PREFIX="export CI=true;"
if [[ -n "$GPU_ID" ]]; then
  ENV_PREFIX="${ENV_PREFIX} export CUDA_VISIBLE_DEVICES='${GPU_ID}';"
fi
if [[ -n "$NPU_ID" ]]; then
  ENV_PREFIX="${ENV_PREFIX} export ASCEND_RT_VISIBLE_DEVICES='${NPU_ID}';"
fi

# 4. Execute synchronously on remote with quiet output on success and bounded tail on failure
set +e
ssh "${SSH_OPTS[@]}" "$HOST" "
  set -o pipefail
  cd ${REMOTE_DIR}
  ${ENV_PREFIX}
  bash -lc $(printf '%q' "$CMD") > ${REMOTE_LOG} 2>&1
  rc=\$?
  if [ \$rc -eq 0 ]; then
    echo \"REMOTE_PASS host=${HOST} dir=${REMOTE_DIR}\"
  else
    echo \"REMOTE_FAIL host=${HOST} dir=${REMOTE_DIR} exit=\$rc log=${REMOTE_LOG}\"
    tail -n ${TAIL_LINES} ${REMOTE_LOG}
  fi
  exit \$rc
"
RC=$?
set -e
exit "$RC"
