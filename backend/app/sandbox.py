"""Execute one test vector in a fresh, constrained container on the configured runner."""

import asyncio
import json
import os
import uuid

import shutil

IMAGE = "agentbench-grader:1"
PYTHON_DRIVER = """import json,sys
job=json.load(sys.stdin)
namespace={}
exec(compile(job['source'],'submission','exec'),namespace)
print(json.dumps(namespace[job['function']](*job['args'])))
"""
SQL_DRIVER = """import json,sys,sqlite3
job=json.load(sys.stdin)
db=sqlite3.connect(':memory:')
for name,rows in job['tables'].items():
    if not rows: continue
    cols=list(rows[0])
    assert name.isidentifier() and all(k.isidentifier() for k in cols)
    q=lambda s:'"'+s+'"'
    db.execute('CREATE TABLE '+q(name)+' ('+','.join(map(q,cols))+')')
    db.executemany('INSERT INTO '+q(name)+' VALUES ('+','.join('?' for _ in cols)+')',[[r[k] for k in cols] for r in rows])
db.execute('PRAGMA query_only=ON')
print(json.dumps(db.execute(job['source']).fetchmany(1001)))
"""


async def run_case(payload, expected, driver):
    if os.getenv("ENABLE_CODE_RUNNER") != "1" or not shutil.which("docker"):
        raise RuntimeError("Isolated code runner unavailable")
    name = "agentbench-case-" + uuid.uuid4().hex
    proc = await asyncio.create_subprocess_exec(
        "docker",
        "run",
        "--name",
        name,
        "--rm",
        "--pull=never",
        "-i",
        "--network=none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--pids-limit=16",
        "--memory=64m",
        "--memory-swap=64m",
        "--cpus=0.5",
        "--user=65534:65534",
        "--ulimit",
        "nofile=32:32",
        "--log-driver=none",
        IMAGE,
        "python",
        "-I",
        "-B",
        "-c",
        driver,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        async with asyncio.timeout(8):
            proc.stdin.write(json.dumps(payload).encode())
            await proc.stdin.drain()
            proc.stdin.close()
            output = bytearray()
            while chunk := await proc.stdout.read(4096):
                output.extend(chunk)
                if len(output) > 65536:
                    return False
            code = await proc.wait()
            if code == 125:
                raise RuntimeError("Isolated code runner unavailable")
            if code:
                return False
            try:
                return json.loads(output) == expected
            except (ValueError, UnicodeError):
                return False
    except TimeoutError:
        return False
    finally:
        if proc.returncode is None:
            proc.kill()
            await proc.wait()
            cleanup = await asyncio.create_subprocess_exec(
                "docker",
                "rm",
                "-f",
                name,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await cleanup.wait()


async def grade(env):
    criteria = env.task["evaluation_criteria"]
    source = env.state["files"][criteria["path"]]
    outcomes = []
    for case in criteria["cases"]:
        if criteria["strategy"] == "unit_tests":
            payload = dict(
                source=source, function=criteria["function"], args=case["args"]
            )
            driver = PYTHON_DRIVER
        else:
            payload = dict(source=source, tables=case["tables"])
            driver = SQL_DRIVER
        outcomes.append(await run_case(payload, case["expected"], driver))
    return sum(outcomes) / len(outcomes)
