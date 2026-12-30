"""Worker entry point: `python -m serviceops_api.worker [--once]`."""

import argparse

from serviceops_api.jobs import worker_loop
from serviceops_api.outbox import process_outbox_once


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    if args.once:
        process_outbox_once()
    worker_loop(once=args.once)


if __name__ == "__main__":
    main()
