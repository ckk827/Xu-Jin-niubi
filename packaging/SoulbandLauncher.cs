using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Text;
using System.Windows.Forms;

[assembly: AssemblyTitle("宿伴 Soulband")]
[assembly: AssemblyDescription("宿伴 Soulband · 大学寝室 AI 伴侣与桌面宠物")]
[assembly: AssemblyCompany("宿伴 Soulband")]
[assembly: AssemblyProduct("宿伴 Soulband")]
[assembly: AssemblyCopyright("Copyright (C) 2026 Soulband")]
[assembly: AssemblyVersion("0.8.2.0")]
[assembly: AssemblyFileVersion("0.8.2.0")]

static class Program
{
    [STAThread]
    static int Main(string[] args)
    {
        try
        {
            string exeDir = AppDomain.CurrentDomain.BaseDirectory;
            string pythonw = Path.Combine(exeDir, "runtime", "pythonw.exe");
            string launcher = Path.Combine(exeDir, "soulband-demo", "portable_launch.pyw");
            if (!File.Exists(pythonw) || !File.Exists(launcher))
            {
                MessageBox.Show(
                    "未找到完整的宿伴运行环境文件，请重新安装宿伴 Soulband。",
                    "宿伴启动失败",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Error
                );
                return 1;
            }

            var sb = new StringBuilder();
            sb.Append('"').Append(launcher).Append('"');

            // Detect installed mode via marker file next to the EXE so user data goes to %LOCALAPPDATA%\Soulband.
            bool hasInstalledArg = false;
            foreach (string a in args)
            {
                if (a == "--installed") hasInstalledArg = true;
                sb.Append(' ');
                if (a.IndexOf(' ') >= 0) sb.Append('"').Append(a).Append('"');
                else sb.Append(a);
            }
            if (!hasInstalledArg && File.Exists(Path.Combine(exeDir, ".installed")))
            {
                sb.Append(" --installed");
            }

            var psi = new ProcessStartInfo
            {
                FileName = pythonw,
                Arguments = sb.ToString(),
                WorkingDirectory = Path.Combine(exeDir, "soulband-demo"),
                UseShellExecute = false,
                CreateNoWindow = true
            };
            Process.Start(psi);
            return 0;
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
