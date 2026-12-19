namespace ModulePlatform.PyfRpc;

/// <summary>Default runtime policy values shared by the RPC client and generated runtimes.</summary>
public static class RpcDefaults
{
    /// <summary>The default per-call RPC timeout, in milliseconds.</summary>
    public const int TimeoutMs = 30_000;

    /// <summary>Whether to restart the backend after a timeout stops it.</summary>
    public const bool RestartOnTimeout = false;

    /// <summary>The crash count that opens the restart circuit; zero disables the breaker.</summary>
    public const int BreakerThreshold = 3;

    /// <summary>The circuit breaker window, in milliseconds.</summary>
    public const int BreakerWindowMs = 120_000;
}
