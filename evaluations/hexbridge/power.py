"""Avoid starting a new ranked match on a nearly empty Mac battery."""
import re
import subprocess
import sys


def low_battery():
    if sys.platform != "darwin":
        return False
    try:
        status = subprocess.check_output(
            ["/usr/bin/pmset", "-g", "batt"], text=True, timeout=3)
    except (OSError, subprocess.SubprocessError):
        return False
    charge = re.search(r"(\d+)%;", status)
    return bool("Battery Power" in status and charge and int(charge[1]) < 25)
