# -*- coding: utf-8 -*-
import shutil
import subprocess as sp
from unittest.mock import MagicMock, patch

import pytest

import dmanage.sync as sync

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

class FakeSFTP:
    """Minimal in-memory SFTP stand-in for testing mkdirR."""

    def __init__(self, existing=None):
        self.existing = set(existing or {"/"})
        self.cwd = "/"
        self.created = []

    def chdir(self, path):
        if path == "/":
            self.cwd = "/"
            return
        target = path if path.startswith("/") else f"{self.cwd.rstrip('/')}/{path}"
        if target not in self.existing:
            raise IOError(f"No such directory: {target}")
        self.cwd = target

    def mkdir(self, name):
        target = f"{self.cwd.rstrip('/')}/{name}"
        self.existing.add(target)
        self.created.append(target)


# ---------------------------------------------------------------------------
# mkdirR tests
# ---------------------------------------------------------------------------

def test_mkdirR_creates_nested_directories():
    sftp = FakeSFTP(existing={"/", "/home"})
    created = sync.mkdirR(sftp, "/home/user/projects/run1")

    assert created is True
    assert sftp.cwd == "/home/user/projects/run1"
    assert sftp.created == [
        "/home/user",
        "/home/user/projects",
        "/home/user/projects/run1",
    ]


def test_mkdirR_existing_directory_returns_false():
    sftp = FakeSFTP(existing={"/", "/home", "/home/user"})
    created = sync.mkdirR(sftp, "/home/user")

    assert created is False
    assert sftp.created == []


def test_mkdirR_root_and_empty():
    sftp = FakeSFTP()
    assert sync.mkdirR(sftp, "/") is False
    assert sftp.cwd == "/"
    assert sync.mkdirR(sftp, "") is False


# ---------------------------------------------------------------------------
# rsync local integration tests (skipped if rsync binary isn't installed)
# ---------------------------------------------------------------------------

@pytest.mark.skipif(shutil.which("rsync") is None, reason="rsync binary not installed")
def test_rsync_local_includes_only_py_and_skips_empty_dirs(tmp_path):
    src = tmp_path / "src"
    dest = tmp_path / "dest"
    src.mkdir()
    dest.mkdir()

    (src / "keep.py").write_text("x = 1\n")
    (src / "ignore.txt").write_text("nope\n")

    sub = src / "sub"
    sub.mkdir()
    (sub / "nested.py").write_text("y = 2\n")

    empty = src / "empty_dir"
    empty.mkdir()

    proc = sync.rsync(f"{src}/", f"{dest}/", verbose=True)

    assert proc.returncode == 0
    assert (dest / "keep.py").exists()
    assert (dest / "sub" / "nested.py").exists()
    assert not (dest / "ignore.txt").exists()
    assert not (dest / "empty_dir").exists()


# ---------------------------------------------------------------------------
# rsync command construction & stderr retry tests (mocked subprocess)
# ---------------------------------------------------------------------------

def test_rsync_normalizes_scalar_args_and_builds_ssh_paths():
    fake_proc = sp.CompletedProcess(args=[], returncode=0, stdout="", stderr="")

    with patch("dmanage.sync.sp.run", return_value=fake_proc) as mock_run:
        sync.rsync(
            "/local/src/",
            "/remote/dest/",
            source_ssh="alice@host1",
            dest_ssh="bob@host2",
            options="-av",
            includes="*.py",
            excludes="*.pyc",
        )

    cmd = mock_run.call_args.args[0]
    assert cmd == [
        "rsync",
        "-av",
        "--include", "*.py",
        "--exclude", "*.pyc",
        "alice@host1:/local/src/",
        "bob@host2:/remote/dest/",
    ]


def test_rsync_retries_on_missing_remote_dir():
    missing_err = sp.CompletedProcess(
        args=[],
        returncode=11,
        stdout="",
        stderr="rsync: mkdir \"/remote/dest\" failed: No such file or directory (2)",
    )
    ok_proc = sp.CompletedProcess(args=[], returncode=0, stdout="ok\n", stderr="")

    with (
        patch("dmanage.sync.sp.run", side_effect=[missing_err, ok_proc]) as mock_run,
        patch("dmanage.sync._create_remote_dir") as mock_mkdir,
    ):
        proc = sync.rsync("/local/src/", "/remote/dest/", dest_ssh="bob@host2")

    assert mock_mkdir.call_count == 1
    mock_mkdir.assert_called_once_with("bob@host2", "/remote/dest/")
    assert mock_run.call_count == 2
    assert proc.returncode == 0


def test_rsync_does_not_retry_on_unrelated_stderr():
    warning_proc = sp.CompletedProcess(
        args=[],
        returncode=0,
        stdout="",
        stderr="Warning: Permanently added 'host2' to the list of known hosts.",
    )

    with (
        patch("dmanage.sync.sp.run", return_value=warning_proc) as mock_run,
        patch("dmanage.sync._create_remote_dir") as mock_mkdir,
    ):
        sync.rsync("/local/src/", "/remote/dest/", dest_ssh="bob@host2")

    mock_mkdir.assert_not_called()
    assert mock_run.call_count == 1


# ---------------------------------------------------------------------------
# paramiko SSH/SFTP wrapper tests
# ---------------------------------------------------------------------------

def test_create_remote_dir_closes_ssh_and_sftp():
    fake_sftp = MagicMock()
    fake_conn = MagicMock()
    fake_conn.__enter__.return_value = fake_conn
    fake_conn.open_sftp.return_value.__enter__.return_value = fake_sftp

    fake_paramiko = MagicMock()
    fake_paramiko.SSHClient.return_value = fake_conn

    with (
        patch("dmanage.sync._require_paramiko", return_value=fake_paramiko),
        patch("dmanage.sync.mkdirR") as mock_mkdirR,
    ):
        sync._create_remote_dir("bob@host2", "/remote/dest")

    fake_conn.connect.assert_called_once_with("host2", username="bob")
    mock_mkdirR.assert_called_once_with(fake_sftp, "/remote/dest")
    fake_conn.__exit__.assert_called_once()
    fake_conn.open_sftp.return_value.__exit__.assert_called_once()


def test_require_paramiko_raises_helpful_error_when_missing():
    real_import = __import__

    def fake_import(name, *args, **kwargs):
        if name == "paramiko":
            raise ImportError("No module named 'paramiko'")
        return real_import(name, *args, **kwargs)

    with patch("builtins.__import__", side_effect=fake_import):
        with pytest.raises(ImportError, match="pip install dmanage\\[paramiko\\]"):
            sync._require_paramiko()
            
if __name__ == "__main__":
    pytest.main([__file__, "-v", "--pdb"])