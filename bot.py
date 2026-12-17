#!/usr/bin/env python3
"""Entry point: python3 bot.py <command> ...  (run inside WSL: wsl -- bash -lc 'cd /mnt/d/Codes/BOTSandbox && python3 bot.py ...')"""
import sys

from pemilu2024_bot.cli import main

if __name__ == "__main__":
    sys.exit(main())
