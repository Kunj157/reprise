"""The command `reprise`."""

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from reprise.recording import RecordingError, read
from reprise.signature import end_of


def main() -> int:
    parser = argparse.ArgumentParser(prog="reprise", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    end = commands.add_parser("end", help="say how a recorded drive ended")
    end.add_argument("recording", type=Path)
    arguments = parser.parse_args()
    try:
        print(json.dumps(asdict(end_of(read(arguments.recording))), indent=2))
    except RecordingError as error:
        print(error, file=sys.stderr)
        return 1
    return 0
