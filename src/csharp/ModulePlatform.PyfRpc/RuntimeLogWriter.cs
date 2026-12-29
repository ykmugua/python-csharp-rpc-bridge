using System;
using System.Globalization;
using System.IO;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace ModulePlatform.PyfRpc;

internal sealed class RuntimeLogWriter
{
    private const int DebugLevel = 10;
    private const int InfoLevel = 20;
    private const int WarnLevel = 30;
    private const int ErrorLevel = 40;

    private readonly object _sync = new();
    private readonly string _rootDirectory;
    private readonly string _moduleName;
    private readonly int _threshold;
    private string? _sessionDate;
    private string? _sessionPath;

    public RuntimeLogWriter(string moduleName, string? logDirectory = null, string? backendDirectory = null)
    {
        _moduleName = SanitizeFileName(moduleName);
        _rootDirectory = ResolveLogRoot(logDirectory, backendDirectory);
        _threshold = ParseLevel(Environment.GetEnvironmentVariable("PYF_LOG_LEVEL"), InfoLevel);
    }

    public void Info(string eventName, string message, JsonObject? fields = null, long? requestId = null, string? method = null) =>
        Write("INFO", "csharp", eventName, message, fields, requestId, method, null);

    public void Warn(string eventName, string message, JsonObject? fields = null, long? requestId = null, string? method = null) =>
        Write("WARN", "csharp", eventName, message, fields, requestId, method, null);

    public void Error(
        string eventName,
        string message,
        JsonObject? fields = null,
        long? requestId = null,
        string? method = null,
        string? trace = null) =>
        Write("ERROR", "csharp", eventName, message, fields, requestId, method, trace);

    public void BeginSession()
    {
        lock (_sync)
        {
            var startedAt = DateTimeOffset.Now;
            _sessionDate = LocalDate(startedAt);
            _sessionPath = CreateSessionPathLocked(startedAt);
        }
    }

    public void Write(
        string level,
        string source,
        string eventName,
        string message,
        JsonObject? fields = null,
        long? requestId = null,
        string? method = null,
        string? trace = null)
    {
        var normalizedLevel = NormalizeLevel(level);
        var rank = LevelRank(normalizedLevel);
        if (rank < _threshold)
            return;
        var now = DateTimeOffset.Now;
        var record = new JsonObject
        {
            ["ts"] = now.ToString("yyyy-MM-ddTHH:mm:ss.fffzzz", CultureInfo.InvariantCulture),
            ["level"] = normalizedLevel,
            ["source"] = source,
            ["module"] = _moduleName,
            ["event"] = eventName
        };
        if (requestId.HasValue)
            record["request_id"] = requestId.Value;
        if (!string.IsNullOrEmpty(method))
            record["method"] = method;
        record["message"] = message;
        if (!string.IsNullOrEmpty(trace))
            record["trace"] = trace;
        if (fields is not null)
            record["fields"] = fields.DeepClone();
        WriteLine(now, record.ToJsonString());
    }

    public bool TryWriteStructuredStderrLine(string line)
    {
        if (string.IsNullOrWhiteSpace(line))
            return false;
        try
        {
            using var document = JsonDocument.Parse(line);
            if (document.RootElement.ValueKind != JsonValueKind.Object)
                return false;
            var root = document.RootElement;
            if (!root.TryGetProperty("ts", out var tsElement) || tsElement.ValueKind != JsonValueKind.String)
                return false;
            if (!root.TryGetProperty("level", out var levelElement) || levelElement.ValueKind != JsonValueKind.String)
                return false;
            if (!root.TryGetProperty("event", out var eventElement) || eventElement.ValueKind != JsonValueKind.String)
                return false;
            var level = NormalizeLevel(levelElement.GetString());
            if (LevelRank(level) < _threshold)
                return true;
            var timestamp = DateTimeOffset.TryParse(
                tsElement.GetString(),
                CultureInfo.InvariantCulture,
                DateTimeStyles.RoundtripKind,
                out var parsed)
                ? parsed
                : DateTimeOffset.Now;
            WriteLine(timestamp, line.TrimEnd('\r', '\n'));
            return true;
        }
        catch (JsonException)
        {
            return false;
        }
        catch (IOException)
        {
            return true;
        }
        catch (UnauthorizedAccessException)
        {
            return true;
        }
    }

    private void WriteLine(DateTimeOffset timestamp, string line)
    {
        try
        {
            lock (_sync)
            {
                var date = LocalDate(timestamp);
                if (_sessionPath is null || !string.Equals(_sessionDate, date, StringComparison.Ordinal))
                {
                    _sessionDate = date;
                    _sessionPath = CreateSessionPathLocked(timestamp);
                }
                if (_sessionPath is null)
                    return;
                using var stream = new FileStream(_sessionPath, FileMode.Append, FileAccess.Write, FileShare.Read);
                using var writer = new StreamWriter(stream, new UTF8Encoding(encoderShouldEmitUTF8Identifier: false));
                writer.Write(line.TrimEnd('\r', '\n'));
                writer.Write('\n');
            }
        }
        catch
        {
            // Logging must never break RPC execution.
        }
    }

    private static string LocalDate(DateTimeOffset timestamp) =>
        timestamp.ToLocalTime().ToString("yyyy-MM-dd", CultureInfo.InvariantCulture);

    private string? CreateSessionPathLocked(DateTimeOffset startedAt)
    {
        try
        {
            var local = startedAt.ToLocalTime();
            var date = local.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture);
            var time = local.ToString("HH_mm_ss", CultureInfo.InvariantCulture);
            var directory = Path.Combine(_rootDirectory, "runtime", date);
            Directory.CreateDirectory(directory);
            var baseName = $"runtime_{_moduleName}_{time}";
            for (var index = 0; ; index++)
            {
                var fileName = index == 0 ? $"{baseName}.log" : $"{baseName}_{index}.log";
                var candidate = Path.Combine(directory, fileName);
                try
                {
                    using (new FileStream(candidate, FileMode.CreateNew, FileAccess.Write, FileShare.Read))
                    {
                    }
                    return candidate;
                }
                catch (IOException) when (File.Exists(candidate))
                {
                }
            }
        }
        catch
        {
            return null;
        }
    }

    private static string ResolveLogRoot(string? configuredDirectory, string? backendDirectory)
    {
        try
        {
            if (!string.IsNullOrWhiteSpace(configuredDirectory))
                return Path.GetFullPath(configuredDirectory!.Trim());
            var environmentDirectory = Environment.GetEnvironmentVariable("PYF_LOG_DIR");
            if (!string.IsNullOrWhiteSpace(environmentDirectory))
                return Path.GetFullPath(environmentDirectory!.Trim());
            var projectRoot = Environment.GetEnvironmentVariable("RPC_PROJECT_ROOT");
            if (!string.IsNullOrWhiteSpace(projectRoot))
                return Path.Combine(Path.GetFullPath(projectRoot!.Trim()), "logs");
            foreach (var candidate in new[] { AppContext.BaseDirectory, Environment.CurrentDirectory, backendDirectory })
            {
                var found = FindProjectRoot(candidate);
                if (found is not null)
                    return Path.Combine(found, "logs");
            }
            return Path.Combine(backendDirectory ?? Environment.CurrentDirectory, "logs");
        }
        catch
        {
            return Path.Combine(Environment.CurrentDirectory, "logs");
        }
    }

    private static string? FindProjectRoot(string? startDirectory)
    {
        if (string.IsNullOrWhiteSpace(startDirectory))
            return null;
        var directory = startDirectory;
        while (!string.IsNullOrWhiteSpace(directory))
        {
            if (File.Exists(Path.Combine(directory, "pyproject.toml")) &&
                File.Exists(Path.Combine(directory, "src", "csharp", "ModulePlatform.csproj")))
                return directory;
            var parent = Directory.GetParent(directory);
            directory = parent?.FullName;
        }
        return null;
    }

    private static string SanitizeFileName(string? moduleName)
    {
        var value = string.IsNullOrWhiteSpace(moduleName) ? "module" : moduleName!.Trim();
        foreach (var invalid in Path.GetInvalidFileNameChars())
            value = value.Replace(invalid, '_');
        return string.IsNullOrWhiteSpace(value) ? "module" : value;
    }

    private static string NormalizeLevel(string? level)
    {
        var upper = (level ?? "INFO").Trim().ToUpperInvariant();
        return upper switch
        {
            "DEBUG" => "DEBUG",
            "WARN" or "WARNING" => "WARN",
            "ERROR" => "ERROR",
            _ => "INFO"
        };
    }

    private static int LevelRank(string level) => level switch
    {
        "DEBUG" => DebugLevel,
        "INFO" => InfoLevel,
        "WARN" => WarnLevel,
        "ERROR" => ErrorLevel,
        _ => InfoLevel
    };

    private static int ParseLevel(string? configured, int fallback) =>
        string.IsNullOrWhiteSpace(configured) ? fallback : LevelRank(NormalizeLevel(configured));
}
