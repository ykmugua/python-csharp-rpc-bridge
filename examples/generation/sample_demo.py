from python_csharp_rpc_bridge import Ref, Out
from python_csharp_rpc_bridge import log_info, log_warn, log_error
import random
import requests
import sample

if __name__ == "__main__":
    data: Ref[float] = Ref(1.0)
    sample.random_num_out(data)
    print(f"random_num_out data.value:{data.value}")
