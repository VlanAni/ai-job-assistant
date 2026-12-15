import json
import subprocess
import sys
import time

from fixtures.parser.fixture_parser import CASES


def docker(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["docker", *args],
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    )


def verify_topology(project: str, backend_network: str) -> tuple[str, str]:
    runner_network = f"{project}_scheduler_runners"
    expected_networks = {
        "scheduler": {runner_network},
        "mock-backend": {backend_network},
        **{f"runner-{source}": {runner_network, backend_network} for source in CASES},
    }
    ids = docker("ps", "-aq", "--filter", f"label=com.docker.compose.project={project}")
    containers = json.loads(docker("inspect", *ids.stdout.splitlines()).stdout)
    services = {c["Config"]["Labels"]["com.docker.compose.service"]: c for c in containers}
    if len(containers) != len(expected_networks) or services.keys() != expected_networks.keys():
        raise RuntimeError(f"unexpected Compose services: {sorted(services)}")
    for service, expected in expected_networks.items():
        container = services[service]
        networks = set(container["NetworkSettings"]["Networks"])
        if not container["State"]["Running"] or networks != expected:
            raise RuntimeError(f"{service}: expected running with {expected}, found {networks}")
        if container["HostConfig"]["PortBindings"]:
            raise RuntimeError(f"{service}: service published host ports")

    (network,) = json.loads(docker("network", "inspect", runner_network).stdout)
    if network["Internal"] is not True:
        raise RuntimeError("scheduler runner network is not internal")
    backend_ip = services["mock-backend"]["NetworkSettings"]["Networks"][backend_network][
        "IPAddress"
    ]
    if not backend_ip:
        raise RuntimeError("mock backend did not get a test network IP")
    return services["scheduler"]["Id"], backend_ip


def verify_scheduler_logs(scheduler_id: str) -> None:
    expected = {
        f"{source}-fixture": (inserted, 0, ignored)
        for source, (_, inserted, ignored) in CASES.items()
    }
    deadline = time.monotonic() + 60
    results = {}
    while time.monotonic() < deadline:
        logs = docker("logs", scheduler_id)
        if logs.stderr:
            raise RuntimeError(f"scheduler produced stderr: {logs.stderr.strip()}")
        results.clear()
        for line in logs.stdout.splitlines():
            record = json.loads(line)
            if record.get("msg") != "parser run result":
                continue
            job_id = record["job_id"]
            if job_id in results or record["level"] != "info":
                raise RuntimeError(f"unexpected scheduler log entry: {record}")
            results[job_id] = (
                record["new_vacancies"],
                record["updated_vacancies"],
                record["ignored"],
            )
        if results == expected:
            return
        if any(expected.get(job_id) != counts for job_id, counts in results.items()):
            raise RuntimeError(f"incorrect counts: expected {expected}, got {results}")
        time.sleep(1)
    raise TimeoutError(f"expected {expected}, got {results}")


if __name__ == "__main__":
    scheduler_id, backend_ip = verify_topology(*sys.argv[1:])
    verify_scheduler_logs(scheduler_id)
    print(backend_ip)
