#!/usr/bin/env bash
# Headless Blender for the "MCP for Blender" tools (ref): no window, no focus, paid generators off.
#   bash bridge.sh start [idle-seconds]   start `blender -b` with the add-on's socket server on localhost:9876
#                                         (quits by itself after idle-seconds without a command, default 1800)
#   bash bridge.sh status                 is something listening on 9876, and which process
#   bash bridge.sh stop                   stop the headless Blender this script started (only that pid)
# One bridge per PC: the MCP server of every chat talks to the same port. A GUI Blender with the add-on
# started takes the port instead; then start refuses and the chat uses that one.
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STATE="${INFRONTOFX_CACHE:-$HOME/.cache/infrontofx}/blender-bridge"
mkdir -p "$STATE"
BLENDER="${BLENDER:-/c/Program Files/Blender Foundation/Blender 5.1/blender.exe}"
PORT=9876

listener_pid() { netstat -ano 2>/dev/null | awk -v p=":$PORT" '$2 ~ p"$" && $4 == "LISTENING" {print $5; exit}'; }

case "${1:-status}" in
  start)
    pid="$(listener_pid)"
    if [ -n "$pid" ]; then echo "already listening on $PORT (pid $pid)"; exit 0; fi
    idle="${2:-1800}"
    ( "$BLENDER" -b --python "$HERE/blender_mcp_headless.py" -- --port "$PORT" --idle-exit "$idle" >"$STATE/bridge.log" 2>&1 & echo $! >"$STATE/bridge.bashpid" )
    for _ in $(seq 1 40); do
      grep -q "headless-mcp: listening" "$STATE/bridge.log" 2>/dev/null && break
      sleep 0.5
    done
    pid="$(listener_pid)"
    if [ -z "$pid" ]; then echo "bridge did not start; log: $STATE/bridge.log"; tail -5 "$STATE/bridge.log"; exit 1; fi
    echo "$pid" >"$STATE/bridge.pid"
    echo "bridge listening on localhost:$PORT (blender pid $pid, quits after ${idle}s idle); log $STATE/bridge.log"
    ;;
  status)
    pid="$(listener_pid)"
    if [ -z "$pid" ]; then echo "no listener on $PORT"; exit 1; fi
    mine="$(cat "$STATE/bridge.pid" 2>/dev/null || true)"
    echo "listening on $PORT: pid $pid $( [ "$pid" = "$mine" ] && echo '(headless bridge)' || echo '(not started by bridge.sh: a GUI Blender?)' )"
    ;;
  stop)
    pid="$(listener_pid)"
    mine="$(cat "$STATE/bridge.pid" 2>/dev/null || true)"
    if [ -z "$pid" ]; then echo "nothing listening on $PORT"; exit 0; fi
    if [ "$pid" != "$mine" ]; then echo "pid $pid on $PORT was not started by bridge.sh; left alone"; exit 1; fi
    taskkill //PID "$pid" //F >/dev/null && rm -f "$STATE/bridge.pid" && echo "stopped bridge pid $pid"
    ;;
  *) sed -n '2,8p' "$0"; exit 2 ;;
esac
