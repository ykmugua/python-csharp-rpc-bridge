using System;
using ModulePlatform;

// Optional runtime policy override (defaults: 30s timeout, no restart on timeout):
// SampleRuntime.Configure(timeoutMs: 30_000, restartOnTimeout: false);

SampleRuntime.Start();
try
{
    Console.WriteLine($"random_num() = {SampleFunctions.Random_num_pyf()}");
    Console.WriteLine($"send_hearbeats = {SampleFunctions.Send_hearbeats_pyf("device-1", "station-1")}");
    Console.WriteLine($"send_test_start = {SampleFunctions.Send_test_start_pyf("device-1", 1, 1, "barcode-001")}");
    Console.WriteLine($"send_test_end = {SampleFunctions.Send_test_end_pyf("device-1", 1, 1, "barcode-001", 0)}");
}
finally
{
    SampleRuntime.Stop();
}
