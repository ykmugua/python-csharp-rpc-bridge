import json
from weakref import ref
from modules import mes_dashboard as dash
from python_csharp_rpc_bridge.ref_out import Ref
import modules.sample as sa
import modules.mes_test_report as report

# a: Ref[bool] = Ref(bool)
# mes_dashboard.send_hearbeats("D100-1", "1", a)
# print(f"a:{a.value}")

print(
    report.parse_test_report_details(
        "E:\\personal\\xqk\\python-csharp-rpc-bridge\\examples\\doc\\read-report\\原始数据.csv"
    )
)
