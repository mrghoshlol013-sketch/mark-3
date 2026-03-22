#!/usr/bin/env python3
"""
Wrapper script to run Telegram_Master from root directory.
This allows: python main.py instead of cd Telegram_Master && python main.py
"""
import sys
import os
from pathlib import Path

# Add Telegram_Master to path
telegram_master_dir = Path(__file__).parent / "Telegram_Master"
sys.path.insert(0, str(telegram_master_dir))

# Change to Telegram_Master directory so relative paths work
os.chdir(telegram_master_dir)

# Import and run the actual main
from main import async_main, parse_args
import asyncio

if __name__ == "__main__":
    args = parse_args()
    asyncio.run(async_main(args))
