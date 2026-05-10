import pathlib
import sys
import pytest
import asyncio
import time

# Bootstrap library path
REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "skills" / "coworker-main" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import coworker_lib

@pytest.mark.asyncio
async def test_async_runner_executes_and_captures_output():
    # Verify that the new async runner can execute a command and capture its stdout/stderr
    runner = coworker_lib.AsyncSubprocessRunner()
    
    cmd = ["echo", "hello world"]
    rc, stdout, stderr, _, _ = await runner.run_with_preview(
        cmd,
        timeout_sec=5,
        preview_lines=2
    )
    
    assert rc == 0
    assert "hello world" in stdout
    assert stderr == ""

@pytest.mark.asyncio
async def test_async_runner_handles_timeout():
    runner = coworker_lib.AsyncSubprocessRunner()
    
    # Run a command that sleeps longer than the timeout
    cmd = ["sleep", "2"]
    
    with pytest.raises(asyncio.TimeoutError):
        await runner.run_with_preview(
            cmd,
            timeout_sec=0.1,
            preview_lines=1
        )

@pytest.mark.asyncio
async def test_async_runner_drains_pipes_continuously():
    runner = coworker_lib.AsyncSubprocessRunner()
    
    # Generate a large amount of output to test pipe draining
    # 100,000 characters > 64KB pipe buffer
    large_output = "a" * 100000
    cmd = ["python3", "-c", f"print('{large_output}')"]
    
    rc, stdout, stderr, _, _ = await runner.run_with_preview(
        cmd,
        timeout_sec=10,
        preview_lines=1
    )
    
    assert rc == 0
    assert len(stdout.strip()) == 100000
