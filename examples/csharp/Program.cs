using System;
using ModulePlatform;

SampleRuntime.Start();
try
{
    Console.WriteLine($"add(20, 22) = {SampleFunctions.Add_pyf(20, 22)}");

    int[] remaining = SampleFunctions.Delete_item_pyf(new[] { 10, 20, 30 }, 1);
    Console.WriteLine($"After delete: [{string.Join(", ", remaining)}]");

    double[] floats = SampleFunctions.Echo_floats_pyf(new[] { 1.25, -2.5, 3.0 });
    Console.WriteLine($"Float array: [{string.Join(", ", floats)}]");

    string[] strings = SampleFunctions.Echo_strings_pyf(new[] { "hello", "你好" });
    Console.WriteLine($"String array: [{string.Join(", ", strings)}]");

    bool[] flags = SampleFunctions.Echo_bools_pyf(new[] { true, false, true });
    Console.WriteLine($"Boolean array: [{string.Join(", ", flags)}]");

    int[][] matrix = SampleFunctions.Echo_int_matrix_pyf(new[]
    {
        new[] { 1, 2 },
        new[] { 3, 4 }
    });
    Console.WriteLine($"Int matrix: [{string.Join("; ", Array.ConvertAll(matrix, row => "[" + string.Join(", ", row) + "]"))}]");

    Class_a dto = SampleFunctions.Fun_b_pyf("hello", 7);
    Console.WriteLine($"DTO Class_a: {dto.Data_1}, {dto.Data_2}, {dto.Data_3:O}");

    var nested = new Class_b { Data_1 = dto, Data_2 = 9 };
    Console.WriteLine($"Nested DTO value: {SampleFunctions.Fun_c_pyf(nested)}");

    using var french = TextProcessor.Create(lang: "fr", verbose: true);
    using var german = TextProcessor.Create(lang: "de", verbose: true);

    Console.WriteLine($"French: {french.Normalize_pyf("  hello   world  ")}");
    Console.WriteLine($"German: {german.Normalize_pyf("  hello   world  ")}");
    Console.WriteLine($"French calls: {french.Get_calls_pyf()}");
    Console.WriteLine($"German calls: {german.Get_calls_pyf()}");

    french.Verbose = false;
    Console.WriteLine($"French verbose: {french.Verbose}");
}
finally
{
    SampleRuntime.Stop();
}
