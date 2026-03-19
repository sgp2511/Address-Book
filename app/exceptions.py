"""
Custom application exceptions.

Defining domain-specific exceptions keeps error-handling logic out of route
handlers and lets the global exception handlers in ``main.py`` produce
consistent HTTP responses.
"""


class AddressNotFoundError(Exception):
    """Raised when an address with the given ID does not exist."""

    def __init__(self, address_id: int) -> None:
        self.address_id = address_id
        super().__init__(f"Address with id {address_id} not found.")
