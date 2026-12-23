import os
import json


RESULT_FILE = os.path.join(
    os.path.dirname(__file__),
    "search_results.json"
)

SORTED_FILE = os.path.join(
    os.path.dirname(__file__),
    "sorted_results.json"
)


def sort_candidates(results):
    return sorted(
        results,
        key=lambda x: (
            x["date"],
            x["facility"],
            x["time_slots"][0]
        )
    )


def main():
    with open(RESULT_FILE, encoding="utf-8") as f:
        results = json.load(f)

    candidates = sort_candidates(results)

    with open(SORTED_FILE, "w", encoding="utf-8") as f:
        json.dump(
            candidates,
            f,
            ensure_ascii=False,
            indent=2
        )

    print("優先順位付け結果:")
    print(json.dumps(
        candidates,
        ensure_ascii=False,
        indent=2
    ))


if __name__ == "__main__":
    main()