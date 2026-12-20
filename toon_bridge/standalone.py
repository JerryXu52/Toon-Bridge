"""Ending a mayapy script.

os._exit() alone, with Maya still initialised, crashes Maya 2027 on its way out: a crash dump in
%TEMP% and Autodesk's error-report window on the desktop for every batch render or test, though
the work was done. Shutting Maya down first ends cleanly; a watchdog still ends the process if
that shutdown hangs, which is why the scripts used os._exit in the first place.
"""
import os
import sys
import threading

SHUTDOWN_SECONDS = 60


def quit_mayapy(code=0):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.flush()
        except Exception:
            pass
    watchdog = threading.Timer(SHUTDOWN_SECONDS, lambda: os._exit(code))
    watchdog.daemon = True
    watchdog.start()
    try:
        import maya.standalone
        maya.standalone.uninitialize()
    except Exception:
        pass
    os._exit(code)
