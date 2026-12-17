#!/usr/bin/env bash
# Wayback recovery, one province at a time (whole-country CDX prefix queries time out).
cd "$(dirname "$0")"
for p in 11 12 13 14 15 16 17 18 19 21 31 32 33 34 35 36 51 52 53 61 62 63 64 65 71 72 73 74 75 76 81 82 91 92 93 94 95 96; do
  echo "=== province $p ==="
  timeout 1800 python3 -u bot.py archive --jenis all --provinsi $p --scope wilayah,hhcw,hr --trees hhcw,hr --images 2>&1 | tail -25
done
