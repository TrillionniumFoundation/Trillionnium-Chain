"""Execute the reviewed V13 derivation of the complete retained package."""
from . import contract

contract.execute_derived('package', globals())
