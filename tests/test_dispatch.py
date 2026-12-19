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
        

if __name__ == "__main__":
    
    pytest.main([__file__, "-v", "--pdb"])

    
    
    
    