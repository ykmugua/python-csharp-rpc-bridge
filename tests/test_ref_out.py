import pytest

from python_csharp_rpc_bridge import Out, Ref
from python_csharp_rpc_bridge.ref_out import OutputNotAssigned


def test_ref_wrapper_holds_initial_and_updated_value():
    ref = Ref(1)
    assert ref.value == 1
    ref.value = 2
    assert ref.value == 2


def test_out_wrapper_requires_assignment_before_read():
    out = Out()
    assert out.assigned is False
    with pytest.raises(RuntimeError, match="not been assigned"):
        _ = out.value
    out.value = 42
    assert out.assigned is True
    assert out.value == 42


def test_output_not_assigned_is_exception_type():
    assert issubclass(OutputNotAssigned, Exception)
