import json
import os
import sys
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener

CASES = {
    "vk": (["scheduler", "--city=Amsterdam", "--city=Москва"], 1, 1),
    "habr": (["scheduler", "--max-pages=1"], 2, 0),
    "yandex": (["scheduler", "--fast-track", "--text=fixture query"], 3, 1),
    "telegram": (["--mode", "scheduler"], 4, 1),
    "hirify": (["--mode", "scheduler", "--max-pages=2"], 5, 1),
    "web3career": (["--mode", "scheduler", "--max-pages=1"], 2, 1),
}


def run(source: str) -> None:
    argv, inserted, ignored = CASES[source]
    if sys.argv[1:] != argv:
        raise SystemExit(f"{source}: expected {argv!r}, received {sys.argv[1:]!r}")
    vacancies = [
        {"source": source, "external_id": f"{source}-{index}"}
        for index in range(inserted + ignored)
    ]
    request = Request(
        os.environ["BACKEND_URL"].rstrip("/") + "/vacancies/batch",
        data=json.dumps({"vacancies": vacancies}).encode(),
        headers={
            "Content-Type": "application/json",
            "X-Parser-Api-Key": os.environ["PARSER_API_KEY"],
        },
    )
    with build_opener(ProxyHandler({})).open(request, timeout=5) as response:
        result = json.load(response)
    if result != {"inserted": inserted, "ignored": ignored}:
        raise SystemExit(f"{source}: unexpected backend response {result!r}")
    Path(os.environ["KIKO_RUN_RESULT_FILE"]).write_text(json.dumps(result), encoding="utf-8")
