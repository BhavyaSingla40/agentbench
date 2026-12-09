"""Run the integration suite against a disposable local PostgreSQL cluster."""

import argparse
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--bin", type=Path, required=True)
parser.add_argument("--temp-dir", type=Path, default=None)
parser.add_argument("--port", type=int, default=55437)
args = parser.parse_args()
flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def postgres(command, *arguments):
    subprocess.run(
        [str(args.bin / command), *map(str, arguments)], check=True, creationflags=flags
    )


with tempfile.TemporaryDirectory(
    prefix="agentbench-pg-", dir=args.temp_dir
) as directory:
    base = Path(directory)
    cluster = base / "cluster"
    password = secrets.token_urlsafe(32)
    credentials = base / "password"
    credentials.write_text(password + "\n")
    postgres(
        "initdb",
        "-D",
        cluster,
        "-U",
        "agentbench",
        "--pwfile",
        credentials,
        "--auth=scram-sha-256",
        "--encoding=UTF8",
        "--no-locale",
    )
    credentials.unlink()
    postgres(
        "pg_ctl",
        "-D",
        cluster,
        "-l",
        base / "server.log",
        "-o",
        f"-h 127.0.0.1 -p {args.port}",
        "-w",
        "start",
    )
    try:
        url = (
            f"postgresql+psycopg://agentbench:{password}@127.0.0.1:{args.port}/postgres"
        )
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-q",
                "--junitxml=../docs/pytest-postgres.xml",
            ],
            check=True,
            cwd=root / "backend",
            env={**os.environ, "TEST_DATABASE_URL": url},
        )
    finally:
        postgres("pg_ctl", "-D", cluster, "-w", "stop")
