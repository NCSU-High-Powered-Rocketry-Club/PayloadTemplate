"""
The main file which will be run on the Raspberry Pi.

It will create the Context object and run the main loop.
"""

import argparse
import sys
import sysconfig

from payload.constants import LOGS_PATH
from payload.context import Context
from payload.data_handling.data_processor import DataProcessor
from payload.data_handling.logger import Logger
from payload.hardware.firm import FIRM
from payload.mock.display import FlightDisplay
from payload.mock.mock_firm import MockFIRM
from payload.mock.mock_logger import MockLogger
from payload.utils import arg_parser


def run_real_flight() -> None:
    """
    Entry point for the application to run the real flight.

    Entered when run with
    `uv run real` or `uvx --from git+... real`.
    """
    # Modify sys.argv to include real as the first argument:
    sys.argv.insert(1, "real")
    args = arg_parser()
    run_flight(args)


def run_mock_flight() -> None:
    """
    Entry point for the application to run the mock flight.

    Entered when run with
    `uvx --from git+... mock` or `uv run mock`.
    """
    # Modify sys.argv to include mock as the first argument:
    sys.argv.insert(1, "mock")
    args = arg_parser()
    run_flight(args)


def run_pretend_flight() -> None:
    """
    Entry point for the application to run the pretend flight.

    Entered when run with
    `uvx --from git+... pretend` or `uv run pretend`.
    """
    # Modify sys.argv to include pretend as the first argument:
    sys.argv.insert(1, "pretend")
    args = arg_parser()
    run_flight(args)


def run_flight(args: argparse.Namespace) -> None:
    """
    Initializes the system components and starts the main loop.

    :param args: Command line arguments determining the program configuration.
    """
    firm, logger, data_processor = create_components(args)

    # Assert that we are running in the free-threaded build, and the GIL is disabled:
    if not bool(sysconfig.get_config_var("Py_GIL_DISABLED")) or sys._is_gil_enabled():
        raise RuntimeError(
            "The program must be run with the GIL disabled for performance reasons. "
            "Make sure you are using Python 3.14t, and set the environment variable `PYTHON_GIL=0`"
            " before running the program."
        )

    # Initialize the Context and display
    context = Context(firm, logger, data_processor)
    flight_display = FlightDisplay(context, args)

    # Run the main flight loop
    run_flight_loop(context, flight_display)


def create_firm_from_args(args: argparse.Namespace):
    """Create the correct FIRM implementation based on CLI args."""
    if args.mode == "real":
        return FIRM()

    if args.mode == "mock":
        return MockFIRM(
            real_time_replay=not args.fast_replay,
            log_file_path=args.path,
        )

    if args.mode == "pretend":
        return FIRM(
            is_pretend=True,
            log_file_path=args.path,
        )

    raise ValueError(f"Unknown mode: {args.mode}")


def create_components(args: argparse.Namespace):
    """Creates the system components needed for the payload system."""
    firm = create_firm_from_args(args)
    if args.mode in ("mock", "pretend"):
        logger = MockLogger(LOGS_PATH, delete_log_file=not args.keep_log_file)
    else:
        logger = Logger(LOGS_PATH)

    data_processor = DataProcessor()
    return firm, logger, data_processor


def run_flight_loop(context: Context, flight_display: FlightDisplay) -> None:
    """Runs the main loop for the code."""
    try:
        context.start()
        flight_display.start()
        while True:
            context.update()
    except KeyboardInterrupt:
        pass
    finally:
        context.stop()
