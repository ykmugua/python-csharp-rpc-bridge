"""示例函数"""

from unittest import enterModuleContext

from python_csharp_rpc_bridge import Ref, Out
from python_csharp_rpc_bridge import log_info, log_warn, log_error
import random


def random_num() -> float:
    return random.uniform(-5.0, -3.0)


def random_number_arr(number_num: int, digit: int) -> list[str]:
    """随机生成条码数组"""
    values: list[str] = [""] * number_num
    for index, value in enumerate(values):
        values[index] = str(
            random.randint(1 * 10 ** (digit - 1), 1 * 10 ** (digit) - 1)
        )
    return values


def random_num_out(data: Ref[float]) -> bool:
    data.value = random.uniform(-5.0, 5.0)
    return True
