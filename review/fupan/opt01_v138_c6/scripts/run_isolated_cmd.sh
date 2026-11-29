#!/bin/bash
# Usage: run_isolated_cmd.sh <log_path> <workdir> <title> <pinned_commit> <command...>
# OS-level net isolation (unshare -rn) is applied BEFORE any Python import.
# python was not on PATH in this environment; python3 is used (3.13.x).
set -u
LOG="$1"
WORK="$2"
TITLE="$3"
PINNED="$4"
shift 4
CMD=("$@")

HOME_ISO="$(dirname "$WORK")/home_$(basename "$WORK")"
TMP_ISO="$(dirname "$WORK")/tmp_$(basename "$WORK")"
rm -rf "$HOME_ISO" "$TMP_ISO"
mkdir -p "$HOME_ISO" "$TMP_ISO"

# serialize command for display
CMD_STR=""
for a in "${CMD[@]}"; do
  CMD_STR+=" $(printf '%q' "$a")"
done
CMD_STR="${CMD_STR# }"

{
  echo "================================================================================"
  echo "$TITLE"
  echo "================================================================================"
  echo "START_UTC: $(date -u '+%Y-%m-%d %H:%M:%S UTC')"
  echo "START_EPOCH: $(date -u '+%s')"
  echo "HOST_DATE_TAIPEI: $(TZ=Asia/Taipei date '+%Y-%m-%d %H:%M:%S %Z')"
  echo "workdir: $WORK"
  echo "pinned_commit: $PINNED"
  echo "command: $CMD_STR"
  echo "note: requested launcher was 'python'; this host has no 'python' on PATH, so python3 was used."
  echo "python3: $(command -v python3) ($(python3 --version 2>&1))"
  echo "network: unshare -rn (applied before import)"
  echo "credentials: env -i (PATH, HOME, TMPDIR, LANG, LC_ALL, PYTHONIOENCODING, TZ only)"
  echo "HOME=$HOME_ISO"
  echo "TMPDIR=$TMP_ISO"
  echo "no reviewer-invoked main(), no live --telegram-test, no history/backtest, no live account, no config.json, no tokens"
  echo "no stub long02_risk; real dependency placed next to Long02.py when that file is used"
  echo "did not rerun old 49/34/20, GPT 27, or PR7 history"
  echo
  echo "----- copy SHA (all regular files under workdir) -----"
  find "$WORK" -type f ! -path '*/__pycache__/*' ! -path '*/.git/*' -print0 | sort -z | xargs -0 sha256sum
  echo
  echo "----- wc -c -----"
  find "$WORK" -type f ! -path '*/__pycache__/*' ! -path '*/.git/*' -print0 | sort -z | xargs -0 wc -c
  echo
  echo "----- confirm no config/token in workdir -----"
  find "$WORK" -type f ! -path '*/.git/*' -printf '%P\n' | sort
  echo
  echo "----- enter unshare -rn + env -i -----"
} > "$LOG"

set +e
unshare -rn env -i \
  PATH="/usr/sbin:/usr/bin:/sbin:/bin:/usr/local/bin" \
  HOME="$HOME_ISO" \
  TMPDIR="$TMP_ISO" \
  LANG=C.UTF-8 \
  LC_ALL=C.UTF-8 \
  PYTHONIOENCODING=utf-8 \
  TZ=UTC \
  /bin/bash -c '
    set -u
    echo "PID=$$ UID=$(id -u) GID=$(id -g)"
    echo
    echo "===== isolated environment (env | sort) ====="
    env | sort
    echo
    echo "===== credential-like env keys (should be empty) ====="
    env | grep -Ei "OKX|API[_-]?KEY|SECRET|PASSPHRASE|TOKEN|PASSWORD|CREDENTIAL|AWS|SSH|TELEGRAM|TG_" || echo "(none matched)"
    echo
    echo "===== network namespace proof (before any import) ====="
    echo "--- ip link ---"
    ip link 2>&1 || true
    echo "--- /proc/net/dev ---"
    cat /proc/net/dev 2>&1 || true
    echo "--- connect attempts (must fail) ---"
    python3 - <<'"'"'PY'"'"'
import socket, sys
targets = [
    ("1.1.1.1", 443),
    ("8.8.8.8", 53),
    ("www.okx.com", 443),
    ("api.telegram.org", 443),
    ("api.telegram.org", 80),
    ("127.0.0.1", 80),
    ("::1", 443),
]
rc = 0
for host, port in targets:
    try:
        if ":" in host and host.count(":") >= 2:
            s = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
        else:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(3)
        try:
            s.connect((host, port))
            print(f"UNEXPECTED SUCCESS connect({host!r}, {port})")
            rc = 1
        except Exception as e:
            print(f"FAIL as required: connect({host!r}, {port}) -> {type(e).__name__}: {e}")
        finally:
            s.close()
    except Exception as e:
        print(f"FAIL as required: socket/connect({host!r}, {port}) -> {type(e).__name__}: {e}")
try:
    import urllib.request
    urllib.request.urlopen("https://api.telegram.org", timeout=3)
    print("UNEXPECTED SUCCESS urllib urlopen https://api.telegram.org")
    rc = 1
except Exception as e:
    print(f"FAIL as required: urllib.urlopen(https://api.telegram.org) -> {type(e).__name__}: {e}")
try:
    import urllib.request
    urllib.request.urlopen("https://www.okx.com", timeout=3)
    print("UNEXPECTED SUCCESS urllib urlopen https://www.okx.com")
    rc = 1
except Exception as e:
    print(f"FAIL as required: urllib.urlopen(https://www.okx.com) -> {type(e).__name__}: {e}")
sys.exit(rc)
PY
    net_rc=$?
    echo "network_proof_exit=$net_rc  (0 means all connects failed as required)"
    if [ "$net_rc" -ne 0 ]; then
      echo "ABORT: network was reachable; tests will not be run."
      exit 90
    fi
    echo
    echo "===== unittest start (import happens after net isolation) ====="
    cd "$1"
    echo "cwd=$PWD"
    shift
    echo "argv: $*"
    python3 "$@"
    test_rc=$?
    echo "===== unittest end rc=$test_rc ====="
    echo
    echo "===== post-test network sockets (should be empty / unreachable) ====="
    echo "--- /proc/net/tcp ---"
    cat /proc/net/tcp 2>&1 || true
    echo "--- /proc/net/tcp6 ---"
    cat /proc/net/tcp6 2>&1 || true
    echo "--- leftover connect to api.telegram.org ---"
    python3 - <<'"'"'PY'"'"'
import socket
s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.settimeout(3)
try:
    s.connect(("api.telegram.org", 443))
    print("UNEXPECTED SUCCESS post-test connect api.telegram.org:443")
except Exception as e:
    print(f"FAIL as required post-test: connect api.telegram.org:443 -> {type(e).__name__}: {e}")
finally:
    s.close()
PY
    echo
    echo "===== leftovers ====="
    echo "--- HOME ---"; ls -la "'"$HOME_ISO"'"
    echo "--- TMPDIR ---"; ls -la "'"$TMP_ISO"'"
    echo "--- find config/secret/credential/token files under HOME/TMPDIR and workdir ---"
    find "'"$HOME_ISO"'" "'"$TMP_ISO"'" "$PWD" \( -iname "config.json" -o -iname "*secret*" -o -iname "*credential*" -o -iname "*token*" \) 2>/dev/null | sed "s/^/FOUND_SENSITIVE: /" || true
    exit $test_rc
  ' _ "$WORK" "${CMD[@]}" >> "$LOG" 2>&1
TEST_RC=$?
set -e

{
  echo
  echo "----- isolation wrapper exit -----"
  echo "TEST_RC=$TEST_RC"
  echo "END_UTC: $(date -u '+%Y-%m-%d %H:%M:%S UTC')"
  echo "END_EPOCH: $(date -u '+%s')"
  echo "END_DATE_TAIPEI: $(TZ=Asia/Taipei date '+%Y-%m-%d %H:%M:%S %Z')"
} >> "$LOG"

exit $TEST_RC
