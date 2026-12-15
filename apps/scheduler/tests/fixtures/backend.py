import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from parser.fixture_parser import CASES


class MockBackend(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path != "/healthz":
            self.send_error(404)
            return
        self.send_json({"status": "ok"})

    def do_POST(self) -> None:
        if self.path != "/api/v1/vacancies/batch":
            self.send_error(404)
            return
        if self.headers.get("X-Parser-Api-Key") != os.environ["PARSER_API_KEY"]:
            self.send_error(401)
            return
        try:
            vacancies = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["vacancies"]
            source = vacancies[0]["source"]
            _, inserted, ignored = CASES[source]
            expected = [
                {"source": source, "external_id": f"{source}-{index}"}
                for index in range(inserted + ignored)
            ]
            if vacancies != expected:
                raise ValueError("unexpected vacancy batch")
        except (IndexError, KeyError, ValueError, TypeError):
            self.send_error(400)
            return
        self.send_json({"inserted": inserted, "ignored": ignored})

    def send_json(self, body: dict) -> None:
        data = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    with ThreadingHTTPServer(("0.0.0.0", 8080), MockBackend) as server:
        server.serve_forever()
