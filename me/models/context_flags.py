"""Context flags that lift the ME write guards.

RPC clients send JSON contexts, so they cannot build these objects.
A plain True would let any caller forge the flag.
"""


class _Flag:
    def __init__(self, name: str) -> None:
        self._name = name

    def __repr__(self) -> str:
        return f"<{self._name}>"

    # Keep identity across context copies
    def __copy__(self) -> "_Flag":
        return self

    def __deepcopy__(self, memo: dict) -> "_Flag":
        return self


CREATE_IN_PROGRESS = _Flag("me_create_in_progress")
ORIGIN_FROM_JUNCO = _Flag("me_origin_from_junco")
