using System;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace ModulePlatform.PyfRpc;

internal sealed class RpcInvocationResult
{
    public JsonNode? Result { get; }
    public JsonObject? Outputs { get; }

    public RpcInvocationResult(JsonNode? result, JsonObject? outputs)
    {
        Result = result;
        Outputs = outputs;
    }

    public T GetResult<T>(string method)
    {
        if (Result is null)
            throw new RpcException("InvalidResponse", $"RPC method {method} returned null, but {typeof(T).Name} was expected.");
        try
        {
            return Result.Deserialize<T>()
                ?? throw new RpcException("InvalidResponse", $"RPC method {method} returned null, but {typeof(T).Name} was expected.");
        }
        catch (JsonException exception)
        {
            throw new RpcException("InvalidResponse", $"Unable to decode the result of {method} as {typeof(T).Name}.", innerException: exception);
        }
    }

    public T GetOutput<T>(string name)
    {
        if (Outputs is null || Outputs[name] is not JsonNode output || output is null)
            throw new RpcException("InvalidResponse", $"RPC response did not contain output '{name}'.");
        try
        {
            return output.Deserialize<T>()
                ?? throw new RpcException("InvalidResponse", $"RPC output '{name}' was null, but {typeof(T).Name} was expected.");
        }
        catch (JsonException exception)
        {
            throw new RpcException("InvalidResponse", $"Unable to decode output '{name}' as {typeof(T).Name}.", innerException: exception);
        }
    }
}
