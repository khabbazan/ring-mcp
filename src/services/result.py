"""`Result`: what the inner modules (`services/`) return instead of raising.

A service call yields `Ok(value)` or `Err(message)`. Only the tool layer unwraps: `.unwrap()` returns the value, or
raises `ApiError` (a `ToolError`) so the model sees the message and can act on it. Expected failures (unknown place,
HTTP 429, a removed ad) are therefore ordinary return values inside `services/`, never exceptions.
"""

from dataclasses import dataclass

from mcp.server.mcpserver.exceptions import ToolError


class ApiError(ToolError):
    """A failed upstream call or a bad argument; its message reaches the model. `status` is the HTTP status, or None."""

    def __init__(self, message: str, status: int | None = None):
        """"""
        super().__init__(message)
        self.status = status


@dataclass(frozen=True, slots=True)
class Ok[T]:
    """A successful result holding `value`."""

    value: T

    def unwrap(self) -> T:
        """The value."""
        return self.value


@dataclass(frozen=True, slots=True)
class Err:
    """A failed result with a message the model can act on."""

    message: str
    status: int | None = None

    def unwrap(self) -> None:
        """Raise the failure as an `ApiError` (a `ToolError`)."""
        raise ApiError(self.message, self.status)

    def error(self) -> ApiError:
        """The failure as an `ApiError`, not raised."""
        return ApiError(self.message, self.status)


type Result[T] = Ok[T] | Err
