import yaml

CONFIG_FILE = "court_priority.yaml"


def get_court_priority(candidate, config):
    """コートの優先度を取得する"""

    for priority_group in config["court_priority"]:
        for facility in priority_group["facilities"]:

            if facility["facility"] != candidate["facility"]:
                continue

            if candidate["court"] in facility["courts"]:
                return priority_group["priority"]

    return 999


def get_time_priority(candidate, config):
    """時間帯の優先度を取得する"""

    for priority_group in config["time_priority"]:

        if candidate["time"] in priority_group["time_slots"]:
            return priority_group["priority"]

    return 999

def sort_candidates(results, config):
    """優先度順に並べ替えた全候補を返す"""

    return sorted(
        results,
        key=lambda x: (
            get_court_priority(x, config),
            get_time_priority(x, config),
        ),
    )
    
def select_best_candidate(results, config):
    """優先度順に並べ替えて最優先候補を返す"""

    if not results:
        return None

    sorted_results = sorted(
        results,
        key=lambda x: (
            get_court_priority(x, config),
            get_time_priority(x, config),
        ),
    )

    return sorted_results[0]


def main(results):
    with open(CONFIG_FILE, encoding="utf-8") as f:
        config = yaml.safe_load(f)

    return select_best_candidate(results, config)


if __name__ == "__main__":

    candidates = [
        {
            "date": "2027-01-10",
            "facility": "富勢運動場",
            "court": "庭球場人工芝４面",
            "time": "15:00-17:00",
        },
        {
            "date": "2027-01-10",
            "facility": "柏の葉庭球場",
            "court": "１番コート",
            "time": "13:00-15:00",
        },
        {
            "date": "2027-01-10",
            "facility": "富勢運動場",
            "court": "庭球場人工芝３面",
            "time": "13:00-15:00",
        },
        {
            "date": "2027-01-10",
            "facility": "富勢運動場",
            "court": "庭球場人工芝５面",
            "time": "11:00-13:00",
        },
    ]

    best_candidate = main(candidates)

    if best_candidate:
        print("最優先候補:")
        print(best_candidate)
    else:
        print("空き候補がありません")