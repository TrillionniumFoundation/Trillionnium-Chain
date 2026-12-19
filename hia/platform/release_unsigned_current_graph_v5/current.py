"""Execute the reviewed V5 derivation of every retained current Release observation."""
from . import contract

contract.execute_derived("current", globals())
