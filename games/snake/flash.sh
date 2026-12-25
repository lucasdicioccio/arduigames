#!/bin/sh
# Compile and upload a sketch to the Uno. usage: ./flash.sh [sketch-dir, default game]
set -e
cd "$(dirname "$0")"
SKETCH=${1:-game}
CLI=${ARDUINO_CLI:-$(command -v arduino-cli || echo "$HOME/extras/installs/arduino-cli_1.5.2-rc.1_Linux_64bit/arduino-cli")}
FQBN=arduino:avr:uno

# The CH340 port moves between ttyUSB0 and ttyUSB1 when the board reconnects.
PORT=${PORT:-$(ls /dev/ttyUSB* 2>/dev/null | head -1)}
[ -n "$PORT" ] || { echo "No /dev/ttyUSB* found - is the board plugged in?" >&2; exit 1; }

"$CLI" compile -b "$FQBN" "$SKETCH"
echo "Uploading to $PORT"
"$CLI" upload -b "$FQBN" -p "$PORT" "$SKETCH"
