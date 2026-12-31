using System;
using ModulePlatform.PyfRpc;

Runtime.Start();
try
{
    string csvPath = @"E:\personal\xqk\python-csharp-rpc-bridge\examples\doc\read-report\原始数据.csv";
    string details = Py.MesTestReport.parse_test_report_details(csvPath);
    Console.WriteLine(details);

    var request = Py.MesTestReport.set_test_report_info(
        null!,
        "71202011752609010004567V8083",
        "C100",
        "D100-1",
        "0",
        "F100-1",
        "0",
        "/",
        "/",
        "/");

    request = Py.MesTestReport.set_test_report_result_info(
        request,
        "2025/4/22 13:55:35.123",
        "00:00:06.300",
        result: 0,
        details,
        isfinalreport: 1);

    string uploadMessage;
    bool uploaded = Py.MesTestReport.upload_test_report(out uploadMessage, request);
    Console.WriteLine($"MES upload result: {uploaded}");
}
finally
{
    Runtime.Stop();
}
