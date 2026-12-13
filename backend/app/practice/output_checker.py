"""Output comparison shared by catalog seed validation and the execution worker."""


def matches_output(checker: str, actual: bytes, expected: str) -> bool:
    expected_bytes = expected.encode("utf-8")
    if checker == "tokens":
        return actual.split() == expected_bytes.split()
    if checker == "exact":
        return actual == expected_bytes
    raise ValueError("Unknown output checker")
