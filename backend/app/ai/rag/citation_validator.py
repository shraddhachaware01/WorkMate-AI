"""An answer is shown only if every citation points to a passage that was actually retrieved.

This checks that citations EXIST. It does not prove the passage supports the sentence.
"""
import re


def validate(text: str, passage_count: int) -> list[int] | None:
    numbers = [int(n) for n in re.findall(r"\[(\d+)\]", text)]
    if not numbers or any(n < 1 or n > passage_count for n in numbers):
        return None
    return sorted(set(numbers))
