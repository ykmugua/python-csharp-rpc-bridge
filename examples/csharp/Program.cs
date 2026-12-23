using System;
using ModulePlatform.PyfRpc;

// Optional runtime policy override (defaults: 30s timeout, no restart on timeout):
// Runtime.Configure(timeoutMs: 30_000, restartOnTimeout: false);

Runtime.Start();
try
{
    double a = 0;
    Py.Sample.Sample_Functions.random_num_out(ref a);
    Console.WriteLine($"random_num_out() = {a},{DateTime.Now}");
    Console.WriteLine($"random_num() = {Py.Sample.Sample_Functions.random_num()},{DateTime.Now}");
    Console.WriteLine($"send_hearbeats = {Py.Mes_api.Mes_api_Functions.send_hearbeats("device-1", "station-1")},{DateTime.Now}");
    Console.WriteLine($"send_test_start = {Py.Mes_api.Mes_api_Functions.send_test_start("device-1", 1, 1, "barcode-001")},{DateTime.Now}");
    Console.WriteLine($"send_test_end = {Py.Mes_api.Mes_api_Functions.send_test_end("device-1", 1, 1, "barcode-001", 0)},{DateTime.Now}");
    Console.WriteLine($"add = {Py.Clac.Clac_Functions.add(2, 3)},{DateTime.Now}");
}
finally
{
    Runtime.Stop();
}
