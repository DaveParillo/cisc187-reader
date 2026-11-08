import importlib.util
from collections import Counter
from pathlib import Path
import unittest


MODULE_PATH = (
    Path(__file__).resolve().parents[1] / "src" / "sort" / "sort_animation_assets.py"
)
SPEC = importlib.util.spec_from_file_location("sort_animation_assets", MODULE_PATH)
assets = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(assets)


class BubbleFramesTests(unittest.TestCase):
    def test_sorted_input_shows_every_pass_without_exchanges(self):
        values = [1, 2, 3, 4, 5]
        frames = assets.bubble_frames(values)
        comparisons = frames[1:-1]

        self.assertEqual(len(comparisons), 10)
        self.assertTrue(all(data == values for data, _, _ in frames))
        # Each pass retires one more value and compares one fewer pair.
        pass_lengths = Counter(
            sum(color == assets.SORTED_COLOR for color in colors.values())
            for _, colors, _ in comparisons
        )
        self.assertEqual(pass_lengths, {0: 4, 1: 3, 2: 2, 3: 1})
        self.assertIn("Pass 4 of 4", comparisons[-1][2])
        self.assertEqual(
            [index for index, color in comparisons[-1][1].items()
             if color == assets.COMPARE_COLOR],
            [0, 1],
        )

    def test_all_cases_finish_every_pass_and_sort_without_mutating_input(self):
        cases = {
            slug: values for slug, (_, values) in assets.case_inputs().items()
        }
        cases.update({
            "nearly_sorted": [2, 1, 3, 4, 5],
            "duplicates": [3, 1, 3, 1, 2],
            "empty": [],
            "singleton": [1],
            "pair": [2, 1],
        })
        for name, values in cases.items():
            with self.subTest(case=name):
                original = values.copy()
                frames = assets.bubble_frames(values)
                self.assertEqual(len(frames) - 2, len(values) * (len(values) - 1) // 2)
                self.assertEqual(frames[-1][0], sorted(values))
                self.assertEqual(frames[-1][2], "Sorted")
                self.assertEqual(values, original)


if __name__ == "__main__":
    unittest.main()
