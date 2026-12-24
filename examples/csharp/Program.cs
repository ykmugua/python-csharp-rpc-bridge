using System;
using ModulePlatform.PyfRpc;

// Optional runtime policy override (defaults: 30s timeout, no restart on timeout):
// Runtime.Configure(timeoutMs: 30_000, restartOnTimeout: false);

Runtime.Start();
try
{
    bool isEnable = false;
    Py.Mes_dashboard.Mes_dashboard_Functions.send_hearbeats("device-1", "station-1", ref isEnable);
    Console.WriteLine($"isEnable = {isEnable},{DateTime.Now}");
    Console.WriteLine($"random_num() = {Py.Sample.Sample_Functions.random_num()},{DateTime.Now}");
    Console.WriteLine($"send_test_start = {Py.Mes_dashboard.Mes_dashboard_Functions.send_test_start("device-1", 1, 1, "barcode-001")},{DateTime.Now}");
    Console.WriteLine($"send_test_end = {Py.Mes_dashboard.Mes_dashboard_Functions.send_test_end("device-1", 1, 1, "barcode-001", 0)},{DateTime.Now}");
    Console.WriteLine($"变量路径 JSON = {Py.Mes_variables.Mes_variables_Functions.get_variables("c.a")},{DateTime.Now}");
}
finally
{
    Runtime.Stop();
}
