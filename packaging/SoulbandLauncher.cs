using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Windows.Forms;

[assembly: AssemblyTitle("宿伴 Soulband")]
[assembly: AssemblyDescription("宿伴 Soulband")]
[assembly: AssemblyCompany("宿伴 Soulband")]
[assembly: AssemblyProduct("宿伴 Soulband")]
[assembly: AssemblyCopyright("Copyright (C) 2026 Soulband")]
[assembly: AssemblyVersion("0.8.2.0")]
[assembly: AssemblyFileVersion("0.8.2.0")]

static class Program
{
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern bool SetDllDirectory(string lpPathName);

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern IntPtr LoadLibrary(string lpFileName);

    [DllImport("kernel32.dll", CharSet = CharSet.Ansi, ExactSpelling = true, SetLastError = true)]
    private static extern IntPtr GetProcAddress(IntPtr hModule, string procName);

    [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
    private delegate int PyMainDelegate(int argc, IntPtr[] argv);

    private static string FindPythonDll(string exeDir, out string pythonHome, out List<string> extraPaths)
    {
        extraPaths = new List<string>();
        // 1. Installed / portable embedded runtime next to Soulband.exe
        string runtimeDir = Path.Combine(exeDir, "runtime");
        string embedDll = Path.Combine(runtimeDir, "python313.dll");
        if (File.Exists(embedDll))
        {
            pythonHome = runtimeDir;
            string pth = Path.Combine(runtimeDir, "python313._pth");
            if (File.Exists(pth))
            {
                foreach (string raw in File.ReadAllLines(pth))
                {
                    string line = raw.Trim();
                    if (string.IsNullOrEmpty(line) || line.StartsWith("#") || line == "import site") continue;
                    string full = Path.IsPathRooted(line) ? line : Path.GetFullPath(Path.Combine(runtimeDir, line));
                    extraPaths.Add(full);
                }
            }
            string sp = Path.Combine(runtimeDir, "Lib", "site-packages");
            if (Directory.Exists(sp)) extraPaths.Add(sp);
            return embedDll;
        }

        // 2. Development workspace with .venv next to Soulband.exe
        string venvCfg = Path.Combine(exeDir, ".venv", "pyvenv.cfg");
        if (File.Exists(venvCfg))
        {
            string home = null;
            foreach (string raw in File.ReadAllLines(venvCfg))
            {
                int eq = raw.IndexOf('=');
                if (eq > 0 && raw.Substring(0, eq).Trim().Equals("home", StringComparison.OrdinalIgnoreCase))
                {
                    home = raw.Substring(eq + 1).Trim();
                    break;
                }
            }
            if (!string.IsNullOrEmpty(home))
            {
                string devDll = Path.Combine(home, "python313.dll");
                if (File.Exists(devDll))
                {
                    pythonHome = home;
                    string venvSp = Path.Combine(exeDir, ".venv", "Lib", "site-packages");
                    if (Directory.Exists(venvSp)) extraPaths.Add(venvSp);
                    return devDll;
                }
            }
        }

        pythonHome = null;
        return null;
    }

    private static bool IsDirectPythonInvocation(string[] args)
    {
        if (args == null || args.Length == 0) return false;
        string first = args[0];
        if (first == "-m" || first == "-c" || first == "-u" || first == "-I" || first == "-s" || first == "-B" || first == "-E" || first == "-O")
            return true;
        if (first.EndsWith(".py", StringComparison.OrdinalIgnoreCase) || first.EndsWith(".pyw", StringComparison.OrdinalIgnoreCase))
            return true;
        return false;
    }

    [STAThread]
    static int Main(string[] args)
    {
        try
        {
            string exePath = Assembly.GetExecutingAssembly().Location;
            string exeDir = Path.GetDirectoryName(exePath) ?? AppDomain.CurrentDomain.BaseDirectory;

            string pythonHome;
            List<string> extraPaths;
            string dllPath = FindPythonDll(exeDir, out pythonHome, out extraPaths);
            if (string.IsNullOrEmpty(dllPath))
            {
                MessageBox.Show(
                    "未找到完整的宿伴运行环境（python313.dll），请重新安装宿伴 Soulband。",
                    "宿伴启动失败",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Error
                );
                return 1;
            }

            string dllDir = Path.GetDirectoryName(dllPath);
            SetDllDirectory(dllDir);

            // Configure environment so embedded CPython resolves stdlib + site-packages while keeping Soulband.exe as host process.
            Environment.SetEnvironmentVariable("PYTHONHOME", pythonHome);
            Environment.SetEnvironmentVariable("PYTHONUTF8", "1");
            Environment.SetEnvironmentVariable("PYTHONNOUSERSITE", "1");

            string demoDir = Path.Combine(exeDir, "soulband-demo");
            if (Directory.Exists(demoDir)) extraPaths.Add(demoDir);
            if (extraPaths.Count > 0)
            {
                string existing = Environment.GetEnvironmentVariable("PYTHONPATH") ?? "";
                var combined = new List<string>(extraPaths);
                if (!string.IsNullOrEmpty(existing)) combined.Add(existing);
                Environment.SetEnvironmentVariable("PYTHONPATH", string.Join(";", combined));
            }

            string curPath = Environment.GetEnvironmentVariable("PATH") ?? "";
            Environment.SetEnvironmentVariable("PATH", dllDir + ";" + curPath);

            IntPtr mod = LoadLibrary(dllPath);
            if (mod == IntPtr.Zero)
            {
                int err = Marshal.GetLastWin32Error();
                MessageBox.Show(
                    "无法加载宿伴运行时（错误码 " + err + "），请重新安装宿伴 Soulband。",
                    "宿伴启动失败",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Error
                );
                return 1;
            }

            IntPtr sym = GetProcAddress(mod, "Py_Main");
            if (sym == IntPtr.Zero)
            {
                MessageBox.Show("宿伴运行时入口缺失（Py_Main）。", "宿伴启动失败", MessageBoxButtons.OK, MessageBoxIcon.Error);
                return 1;
            }
            var pyMain = (PyMainDelegate)Marshal.GetDelegateForFunctionPointer(sym, typeof(PyMainDelegate));

            var pyArgs = new List<string> { exePath };
            if (IsDirectPythonInvocation(args))
            {
                pyArgs.AddRange(args);
            }
            else
            {
                string launcher = Path.Combine(demoDir, "portable_launch.pyw");
                if (!File.Exists(launcher))
                {
                    MessageBox.Show("未找到宿伴启动脚本，请重新安装宿伴 Soulband。", "宿伴启动失败", MessageBoxButtons.OK, MessageBoxIcon.Error);
                    return 1;
                }
                Directory.SetCurrentDirectory(demoDir);
                pyArgs.Add(launcher);
                bool hasInstalledArg = false;
                foreach (string a in args)
                {
                    if (a == "--installed") hasInstalledArg = true;
                    pyArgs.Add(a);
                }
                if (!hasInstalledArg && File.Exists(Path.Combine(exeDir, ".installed")))
                {
                    pyArgs.Add("--installed");
                }
            }

            IntPtr[] argvPtrs = new IntPtr[pyArgs.Count];
            try
            {
                for (int i = 0; i < pyArgs.Count; i++)
                {
                    argvPtrs[i] = Marshal.StringToHGlobalUni(pyArgs[i]);
                }
                return pyMain(argvPtrs.Length, argvPtrs);
            }
            finally
            {
                for (int i = 0; i < argvPtrs.Length; i++)
                {
                    if (argvPtrs[i] != IntPtr.Zero) Marshal.FreeHGlobal(argvPtrs[i]);
                }
            }
        }
        catch (Exception ex)
        {
            MessageBox.Show(
                "启动宿伴时发生错误：\n" + ex.Message,
                "宿伴启动失败",
                MessageBoxButtons.OK,
                MessageBoxIcon.Error
            );
            return 1;
        }
    }
}
