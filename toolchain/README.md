# Local Zig compiler

The `examples/generation/build.bat` `pack` mode uses Nuitka's Zig compiler mode. Put the
Windows x86_64 Zig distribution in a directory under `toolchain/` whose name
starts with `zig-`, for example:

```text
toolchain/zig-x86_64-windows-0.17.0/zig.exe
```

The batch file finds the `zig.exe`, adds its directory to `PATH` for that
pack build, and invokes Nuitka with `--zig`. Keep exactly one `toolchain/zig-*`
directory to avoid ambiguity. Zig toolchain files are ignored by Git and are
not included in source control.

When pack is used, examples/generation/build.bat first backs up the selected Python entry file into examples/generation/bak/ using a timestamped filename. The build output directory itself comes from examples/generation/build.json: outputRoot must be an absolute path and artifacts are written directly into it. The repository-root setup.ps1 checks for Zig under toolchain/zig-* and offers to download Zig 0.17.0 after confirmation.

