from python_csharp_rpc_bridge import Ref, Out
from python_csharp_rpc_bridge import log_info, log_warn, log_error
import random


def random_num() -> float:
    return random.uniform(-5.0, -3.0)


def random_num_out(data: Ref[float]) -> bool:
    data.value = random.uniform(-5.0, 5.0)
    return True
