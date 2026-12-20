# -*- coding: utf-8 -*-
import pytest
from helpers.dispatch_object import TestDispatcher
from pathlib import Path
import threading
import time
from dmanage.dispatch._job import DispatchList,DispatchDict

try:
    import Pyro5.api
    HAS_PYRO5 = True
except ImportError:
    HAS_PYRO5 = False

host= '127.0.0.1'
port = 44444
script_dir = Path(__file__)
model_path = script_dir.parent / "helpers/dispatch_model/dispatch_model.py"

job_parameters = [{'var0':1.0, 'var1':2.0},
                  {'var0':1.0, 'var1':3.0}]


def wait_for_jobs(dispatch, timeout=30.0, poll_interval=0.1):
    """Poll a local Dispatcher or Pyro5 Proxy until no jobs are active."""
    active_states = {"PENDING", "RUNNING", "QUEUED", "SUBMITTED"}
    start = time.time()

    while True:
        jobs = dispatch.get_jobs()
        if jobs and all(j["status"] not in active_states for j in jobs):
            return jobs

        if time.time() - start > timeout:
            statuses = [j["status"] for j in jobs]
            raise TimeoutError(
                f"Jobs did not finish within {timeout}s. Last statuses: {statuses}"
            )

        time.sleep(poll_interval)

@pytest.fixture
def dispatch_rpc_uri():
    """Start a local Pyro5 daemon hosting TestDispatcher in a background thread."""
    if not HAS_PYRO5:
        pytest.skip("Pyro5 is not installed")

    from dmanage.utils.serializers import register_core_serializers
    register_core_serializers()

    daemon = Pyro5.api.Daemon(host="127.0.0.1", port=44445)
    uri = daemon.register(TestDispatcher, objectId="ProxyDispatch")

    thread = threading.Thread(target=daemon.requestLoop, daemon=True)
    thread.start()

    try:
        yield uri
    finally:
        daemon.shutdown()
        thread.join(timeout=2)
        daemon.close()

def test_dispatch():
    """Local (non-RPC) dispatch test."""
    dispatch = TestDispatcher()
    dispatch.set_poll_interval(1.0)
    for job_parameter in job_parameters:
        dispatch.create_job(model_path, job_params=job_parameter, nc=1)
    jobs = dispatch.get_jobs()
    assert jobs[0]["status"] == "PENDING"
    dispatch.submit_pending()
    finished_jobs = wait_for_jobs(dispatch,timeout=7.0)
    assert all(j["status"] == "COMPLETED" for j in finished_jobs)
    dispatch.verify_jobs()
    dispatch.delete_run_base()
    
def test_dispatch_rpc(dispatch_rpc_uri):
    """Test dispatch over Pyro5 RPC without dmanage-factory."""
    with Pyro5.api.Proxy(dispatch_rpc_uri) as dispatch:
        dispatch.set_poll_interval(1.0)

        for job_parameter in job_parameters:
            # Passing `model_path` (a Path) verifies the PathStr serializer hook
            dispatch.create_job(model_path, job_params=job_parameter, nc=1)

        jobs = dispatch.get_jobs()
        assert isinstance(jobs,(DispatchList))     # checks dispatch serializers
        assert isinstance(jobs[0],(DispatchDict))     # checks dispatch serializers
        assert len(jobs) >= len(job_parameters)
        assert jobs[0]["status"] == "PENDING"
        dispatch.submit_pending()
        finished_jobs = wait_for_jobs(dispatch,timeout=5.0)
        assert all(j["status"] == "COMPLETED" for j in finished_jobs)
        dispatch.verify_jobs()
        dispatch.delete_run_base()

def test_duplicate_job_id_raises():
    """Creating two jobs with the same explicit job_id should raise ValueError."""
    dispatch = TestDispatcher()
    try:
        dispatch.create_job(model_path, job_params=job_parameters[0], job_id="dup_id", nc=1)
        with pytest.raises(ValueError, match="already exists"):
            dispatch.create_job(model_path, job_params=job_parameters[1], job_id="dup_id", nc=1)
    finally:
        dispatch.delete_run_base()


def test_duplicate_run_path_raises(tmp_path):
    """Two queued/active jobs claiming the same run_path should raise ValueError."""
    dispatch = TestDispatcher()
    run_dir = tmp_path / "shared_run"
    try:
        # First job claims run_dir (doesn't exist on disk yet)
        dispatch.create_job(model_path, run_path=run_dir, nc=1)

        # Second job claims the exact same run_dir before the first runs
        with pytest.raises(ValueError, match="Run path"):
            dispatch.create_job(model_path, run_path=run_dir, nc=1)
    finally:
        dispatch.delete_run_base()


def test_duplicate_run_path_relative_normalization_raises(tmp_path, monkeypatch):
    """Equivalent paths (e.g. './shared_run' vs absolute) must still be caught."""
    dispatch = TestDispatcher()
    monkeypatch.chdir(tmp_path)
    abs_run_dir = tmp_path / "shared_run"
    rel_run_dir = Path("./shared_run")

    try:
        dispatch.create_job(model_path, run_path=abs_run_dir, nc=1)
        with pytest.raises(ValueError, match="Run path"):
            dispatch.create_job(model_path, run_path=rel_run_dir, nc=1)
    finally:
        dispatch.delete_run_base()


def test_non_empty_run_path_raises(tmp_path):
    """Submitting a job pointing to a non-empty directory should raise FileExistsError."""
    dispatch = TestDispatcher()
    existing_dir = tmp_path / "already_used"
    existing_dir.mkdir(parents=True)
    (existing_dir / "leftover.txt").write_text("existing data")

    try:
        with pytest.raises(FileExistsError, match="not empty"):
            dispatch.create_job(model_path, run_path=existing_dir, nc=1)
    finally:
        dispatch.delete_run_base()


def test_duplicate_run_path_rpc(dispatch_rpc_uri, tmp_path):
    """Verify collision validation also triggers properly over Pyro5 RPC."""
    run_dir = tmp_path / "rpc_shared_run"
    with Pyro5.api.Proxy(dispatch_rpc_uri) as dispatch:
        try:
            dispatch.create_job(model_path, run_path=run_dir, nc=1)
            with pytest.raises(ValueError, match="Run path"):
                dispatch.create_job(model_path, run_path=run_dir, nc=1)
        finally:
            dispatch.delete_run_base()



if __name__ == "__main__":
    
    pytest.main([__file__, "-v", "--pdb"])

    
    
    
    