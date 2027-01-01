"""Compile task-local stage tracking for MXU, where there is no Python event sink."""

from copy import deepcopy


def compile_mainline(source):
    graph = deepcopy(source)
    detail = graph["MainRecord"]
    next_actions = detail["next"]
    shortcut = graph.pop("MainNext")
    number = r"[1-9][0-9]?"
    dash = "[-－]"

    # Only initial positioning and recovery use the overview. The anchors belong
    # to this MaaFramework task and are replaced when the overview is revisited.
    graph["MainCurrent"]["next"] = ["MainLocate", "[Anchor]MainSameChapter", "MainChapter"]
    graph["MainLocate"]["next"] = [f"MainChapterId{i}" for i in range(1, 100)]
    graph["MainRecord"] = {
        **detail,
        "next": [f"MainRemember{i}" for i in range(1, 100)],
    }
    for i in range(1, 100):
        graph[f"MainChapterId{i}"] = {
            **detail, "expected": [f"^{i}{dash}{number}$"],
            "anchor": {"MainSameChapter": f"MainSameChapter{i}"},
            "next": ["MainRecord"],
        }
        graph[f"MainSameChapter{i}"] = {
            "recognition": "OCR", "only_rec": True,
            "roi": [1060, 603, 116, 30], "threshold": 0.85,
            "expected": [f"^CHAPTER *{i}$"],
            "next": ["[Anchor]MainExpected", "MainChapter"],
        }
        # Reuse this node after clicking the next marker. Verify the stage a
        # second time in the opened detail before allowing either action.
        expected = [f"^{number}{dash}{i}$"]
        graph[f"MainRemember{i}"] = {
            **detail, "expected": expected,
            "anchor": {"MainExpected": f"MainNext{i + 1}" if i < 99 else "MainChapter"},
            "next": next_actions,
        }
        if i > 1:
            move = deepcopy(shortcut)
            move["all_of"][1]["expected"] = expected
            move["next"] = [f"MainRemember{i}"]
            graph[f"MainNext{i}"] = move
    return graph
