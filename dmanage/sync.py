# -*- coding: utf-8 -*-
import os
import subprocess as sp

from dmanage.utils.objinfo import is_iterable

__all__ = ["mkdirR", "DirSync", "rsync"]


def _require_paramiko():
    """Lazy-import paramiko so local syncing works without it installed."""
    try:
        import paramiko
        return paramiko
    except ImportError as exc:
        raise ImportError(
            "Module 'paramiko' must be installed to use remote directory creation "
            "or SFTP helpers. Install it with 'pip install dmanage[paramiko]'."
        ) from exc


def mkdirR(sftp, remote_directory):
    """Change to this directory, recursively making new folders if needed.
    Returns True if any folders were created.
    """
    if remote_directory == "/":
        sftp.chdir("/")
        return False
    if remote_directory == "":
        return False

    try:
        sftp.chdir(remote_directory)
        return False
    except IOError:
        dirname, basename = os.path.split(remote_directory.rstrip("/"))
        mkdirR(sftp, dirname)
        sftp.mkdir(basename)
        sftp.chdir(basename)
        return True


class DirSync:
    """Uses dirsync. Can only sync local dirs or mounted remote dirs.
    NOT USED, BUT KEPT FOR REFERENCE.
    """

    def __init__(self, source, target, keep=".py", ignore=None):
        self.source = source
        self.target = target
        self.include = ("^.*\\.py$",)
        self.ignoreHidden = "/\\."   # hidden files with "." prefix
        self.ignoreCache = "/_"      # hidden files with "_" prefix
        self.ignoreLogs = ("nohup", ".log")

    def sync(self, source, dest, action="sync"):
        import dirsync
        return dirsync.sync(source, dest, action=action, only=self.include)


def _create_remote_dir(dest_ssh, dest):
    """Create a missing remote directory over SSH/SFTP and close connections cleanly."""
    paramiko = _require_paramiko()
    userhost = dest_ssh.split("@")
    host = userhost[-1]
    user = userhost[0] if len(userhost) > 1 else None

    with paramiko.SSHClient() as conn:
        conn.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        conn.connect(host, username=user)
        with conn.open_sftp() as sftp:
            mkdirR(sftp, dest)


def _run_rsync(command):
    """Run an rsync subprocess, print output, and return (proc, missing_dir)."""
    proc = sp.run(command, capture_output=True, text=True)
    missing_dir = False

    for line in proc.stdout.splitlines():
        print(line)
    for line in proc.stderr.splitlines():
        if "No such file or directory" in line:
            missing_dir = True
        print(line)

    return proc, missing_dir


def rsync(
    source,
    dest,
    source_ssh=None,
    dest_ssh=None,
    options=("-am",),
    includes=("*.py", "*/"),
    excludes=("*",),
    verbose=False,
):
    """Wrapper for the rsync terminal call (Linux/macOS).

    The defaults include ONLY `.py` files by excluding all files ('*') and
    including only python files and directories (`("*.py", "*/")`). The `-m`
    option prevents creating empty directories.

    Common rsync options:
    -a: --archive (recursive)
    -m: don't create empty directories
    -n: dry run (don't sync)
    -ic: show changed files
    """
    if not is_iterable(options):
        options = (options,)
    if not is_iterable(includes):
        includes = (includes,)
    if not is_iterable(excludes):
        excludes = (excludes,)

    source_rsync = f"{source_ssh}:{source}" if source_ssh is not None else source
    dest_rsync = f"{dest_ssh}:{dest}" if dest_ssh is not None else dest

    include_opts = [arg for pattern in includes for arg in ("--include", pattern)]
    exclude_opts = [arg for pattern in excludes for arg in ("--exclude", pattern)]
    command = ["rsync", *options, *include_opts, *exclude_opts, source_rsync, dest_rsync]

    if verbose:
        print(" ".join(command))

    proc, missing_dir = _run_rsync(command)

    if missing_dir and dest_ssh:
        print(f"Creating base directory: '{dest}'")
        _create_remote_dir(dest_ssh, dest)

        print("Attempting to re-sync...")
        proc, _ = _run_rsync(command)

    return proc