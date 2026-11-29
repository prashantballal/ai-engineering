"""Live check of the agent's decisions against a running service.

    uv run python scripts/decision_check.py [--url http://127.0.0.1:8010] [--runs 1]

Each case says what a good agent does. The table shows what it actually did, so a
prompt change can be measured instead of eyeballed. Model output varies: use --runs 3.
"""

import argparse
import uuid

import httpx

CASES: list[tuple[str, set[str]]] = [
    # message, acceptable first decisions
    ("thanks, that's all I needed!", {"answer"}),
    ("what should I pack for a day hike?", {"answer"}),
    ("Find me an easy lake walk where I can bring my dog", {"search"}),
    ("a short flat walk for a toddler", {"search"}),
    ("something with a waterfall", {"search"}),
    ("a hard climb with big views", {"search"}),
    ("is Thunder Gorge Trail ok for dogs?", {"search"}),
    ("recommend a trail", {"clarify", "answer"}),  # a question in plain text is fine
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8010")
    parser.add_argument("--runs", type=int, default=1)
    args = parser.parse_args()
    ok = total = 0
    print("| message | expected | got | ok |\n|---|---|---|---|")
    with httpx.Client(timeout=120) as client:
        for message, expected in CASES:
            for _ in range(args.runs):
                body = {"message": message, "thread_id": uuid.uuid4().hex}
                reply = client.post(f"{args.url}/chat", json=body).json()
                first = (reply["decisions"] or ["blocked"])[0]
                good = first in expected
                ok, total = ok + good, total + 1
                print(
                    f"| {message} | {'/'.join(sorted(expected))} | "
                    f"{' → '.join(reply['decisions'])} | {'✅' if good else '❌'} |"
                )
    print(f"\n{ok}/{total} decisions as expected")


if __name__ == "__main__":
    main()
