"""Server errors: full details go to the logs, never to the client."""
import logging

from fastapi import HTTPException

logger = logging.getLogger("app.errors")


def server_error(message: str, exc: BaseException | None = None) -> HTTPException:
    """Log the real exception and return a generic 500 that leaks no internals (SQL, paths, keys)."""
    if exc is not None:
        logger.error("%s: %s", message, exc, exc_info=exc)
    return HTTPException(status_code=500, detail=f"{message} Please try again.")
