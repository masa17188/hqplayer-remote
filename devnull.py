"""Windows has a device named NUL that swallows everything written to it. On a few computers it cannot be opened (its driver is missing or
switched off). Every program that was to be started with its output thrown away then failed with "No such file or directory: 'nul'", and the Roon
extension never appeared. On such a computer, and only there, an empty temporary file takes the place of the device."""
import os
import subprocess
import tempfile
import uuid


def usable() -> bool:
    try:
        os.close(os.open(os.devnull, os.O_RDWR))
        return True
    except OSError:
        return False


def fix() -> bool:
    """True if the stand-in is in use."""
    if os.name != "nt" or usable():
        return False
    try:
        folder = tempfile.gettempdir()
        stand_in = os.path.join(folder, "hqp-remote-nul.tmp")
        os.close(os.open(stand_in, os.O_RDWR | os.O_CREAT | os.O_TRUNC))
    except OSError:
        return False

    def fresh(self):
        # one file for each program that is started: nobody reads what another one has written. Windows deletes it when the last program closes it
        if not hasattr(self, "_devnull"):
            self._devnull = os.open(os.path.join(folder, f"hqp-remote-{uuid.uuid4().hex}.tmp"),
                                    os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_BINARY | os.O_TEMPORARY | os.O_NOINHERIT)
        return self._devnull

    os.devnull = stand_in                          # for everything that opens it by name
    if hasattr(subprocess.Popen, "_get_devnull"):  # for subprocess.DEVNULL
        subprocess.Popen._get_devnull = fresh
    return True
