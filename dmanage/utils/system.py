# -*- coding: utf-8 -*-

import subprocess as sp
import sys
import bdb
def check_active_procs(procName, procType=None):
    if procType == None:
        checkVorpalProc=sp.Popen('ps aux | grep ' + procName, shell=True, executable='/bin/bash', stdout=sp.PIPE, stderr=sp.PIPE)
    else:
        checkVorpalProc=sp.Popen('ps aux | grep ' + procType + ' | grep ' + procName, shell=True, executable='/bin/bash', stdout=sp.PIPE, stderr=sp.PIPE)

    output, err = checkVorpalProc.communicate()
    print(output)
    usedProcs = len(output.decode('ascii').split('\n'))-1
    return usedProcs


def is_debugging():
    """Returns True if running under any major Python debugger (Spyder, VS Code, PyCharm, pdb, ipdb)."""
    # 1. Classic trace-based debuggers (Spyder, pdb, ipdb, debugpy/pydevd on Python <= 3.11)
    if sys.gettrace() is not None:
        return True

    # 2. Python 3.12+ sys.monitoring debuggers (newer VS Code debugpy, PyCharm pydevd, Python 3.14+ pdb)
    if hasattr(sys, 'monitoring'):
        if sys.monitoring.get_tool(sys.monitoring.DEBUGGER_ID) is not None:
            return True

    # 3. Active Bdb/Pdb/SpyderPdb instance on the call stack (e.g., paused at breakpoint())
    frame = sys._getframe()
    while frame is not None:
        if isinstance(frame.f_locals.get('self'), bdb.Bdb):
            return True
        frame = frame.f_back

    return False