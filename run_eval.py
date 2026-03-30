#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path

from crs_robust_eval.pipeline import RobustnessPipeline


def main() -> None:
    parser = argparse.ArgumentParser(description='Run multi-turn CRS robustness evaluation')
    parser.add_argument('--config', type=Path, required=True, help='Path to YAML config')
    parser.add_argument('--dry-run', action='store_true', help='Generate cases and commands only')
    parser.add_argument('--only-system', type=str, default='', help='Run a single system key from config.systems')
    args = parser.parse_args()

    pipeline = RobustnessPipeline(config_path=args.config)
    pipeline.run(dry_run=args.dry_run, only_system=args.only_system.strip() or None)


if __name__ == '__main__':
    main()
