from typing import Literal, TypedDict


class Suggestion(TypedDict):
    message: str
    level: Literal["high", "medium", "low"]
