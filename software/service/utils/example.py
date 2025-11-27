# This utils/ directory is meant for reusable utility functions and classes.
# These utilities should be generic and not tied to specific business logic.
# Examples include data transformations, common validators, and helper functions.
# Utils also not meant for core dependencies or services. Such components should go into
# dependencies/ or services/ directories.

from datetime import datetime


def format_timestamp(timestamp: float) -> str:
    """Example utility function only for illustration purposes"""

    dt_object = datetime.fromtimestamp(timestamp)
    return dt_object.strftime('%Y-%m-%d %H:%M:%S')
