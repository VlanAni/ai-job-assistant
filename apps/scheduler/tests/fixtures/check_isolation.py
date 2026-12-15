import json
import socket
import sys
from http.client import HTTPConnection


def main(backend_ip: str) -> None:
    runner = HTTPConnection("runner-vk", 8000, timeout=5)
    try:
        runner.request("GET", "/openapi.json")
        response = runner.getresponse()
        if response.status != 200 or "/v1/runs" not in json.load(response)["paths"]:
            raise SystemExit("runner endpoint is unreachable from the scheduler network")
    finally:
        runner.close()

    try:
        connection = socket.create_connection((backend_ip, 8080), timeout=2)
    except OSError:
        return
    connection.close()
    raise SystemExit("backend TCP port is reachable from the scheduler network")


if __name__ == "__main__":
    main(sys.argv[1])
