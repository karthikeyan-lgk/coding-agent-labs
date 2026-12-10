"""A filter language for stock rows. See TASK.md, part B."""


class QueryError(ValueError):
    pass


def compile_query(text: str):
    raise NotImplementedError


def select(rows: list, text: str) -> list:
    raise NotImplementedError
