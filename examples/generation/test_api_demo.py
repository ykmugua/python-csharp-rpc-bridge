import json
from weakref import ref
from modules import mes_dashboard
from python_csharp_rpc_bridge.ref_out import Ref
import modules.sample as sa

# a: Ref[bool] = Ref(bool)
# mes_dashboard.send_hearbeats("D100-1", "1", a)
# print(f"a:{a.value}")

print(sa.random_number_arr(5, 5))
