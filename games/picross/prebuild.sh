#!/bin/sh
# Regenerate puzzles.h from puzzles.txt and check every puzzle is line-solvable.
exec python3 "$(dirname "$0")/gen.py"
