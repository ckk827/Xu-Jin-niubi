using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Markup;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;
using Microsoft.Win32;
using WinForms = System.Windows.Forms;

[assembly: AssemblyTitle("宿伴 Soulband 安装程序")]
[assembly: AssemblyDescription("宿伴 Soulband 官方安装向导")]
[assembly: AssemblyCompany("宿伴 Soulband")]
[assembly: AssemblyProduct("宿伴 Soulband")]
[assembly: AssemblyCopyright("Copyright (C) 2026 Soulband")]
[assembly: AssemblyVersion("0.8.2.0")]
[assembly: AssemblyFileVersion("0.8.2.0")]

namespace SoulbandSetup
{
    internal static class NativeDpi
    {
        [DllImport("user32.dll")]
        private static extern bool SetProcessDpiAwarenessContext(IntPtr dpiContext);

        [DllImport("shcore.dll")]
        private static extern int SetProcessDpiAwareness(int awareness);

        public static void EnableCrispHighDpi()
        {
            try
            {
                // DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4
                if (!SetProcessDpiAwarenessContext(new IntPtr(-4)))
                {
                    SetProcessDpiAwareness(2);
                }
            }
            catch
            {
                try { SetProcessDpiAwareness(2); } catch { }
            }
        }
    }

    internal sealed class SubStream : Stream
    {
        private readonly Stream _base;
        private readonly long _offset;
        private readonly long _length;
        private long _pos;

        public SubStream(Stream baseStream, long offset, long length)
        {
            _base = baseStream;
            _offset = offset;
            _length = length;
            _pos = 0;
            _base.Position = _offset;
        }

        public override bool CanRead { get { return true; } }
        public override bool CanSeek { get { return true; } }
        public override bool CanWrite { get { return false; } }
        public override long Length { get { return _length; } }
        public override long Position
        {
            get { return _pos; }
            set
            {
                if (value < 0 || value > _length) throw new ArgumentOutOfRangeException("value");
                _pos = value;
            }
        }

        public override int Read(byte[] buffer, int offset, int count)
        {
            long remaining = _length - _pos;
            if (remaining <= 0) return 0;
            if (count > remaining) count = (int)remaining;
            _base.Position = _offset + _pos;
            int read = _base.Read(buffer, offset, count);
            _pos += read;
            return read;
        }

        public override long Seek(long offset, SeekOrigin origin)
        {
            long target = origin == SeekOrigin.Begin ? offset
                        : origin == SeekOrigin.Current ? _pos + offset
                        : _length + offset;
            if (target < 0 || target > _length) throw new ArgumentOutOfRangeException("offset");
            _pos = target;
            return _pos;
        }

        public override void Flush() { }
        public override void SetLength(long value) { throw new NotSupportedException(); }
        public override void Write(byte[] buffer, int offset, int count) { throw new NotSupportedException(); }
    }

    internal static class PayloadReader
    {
        public static readonly byte[] Magic = Encoding.ASCII.GetBytes("SBNDZIP1");

        public static bool TryFindPayload(string exePath, out long payloadOffset, out long payloadLength)
        {
            payloadOffset = 0;
            payloadLength = 0;
            var fi = new FileInfo(exePath);
            if (!fi.Exists || fi.Length < 16) return false;
            using (var fs = new FileStream(exePath, FileMode.Open, FileAccess.Read, FileShare.Read))
            {
                fs.Position = fi.Length - 16;
                byte[] footer = new byte[16];
                if (fs.Read(footer, 0, 16) != 16) return false;
                for (int i = 0; i < 8; i++)
                {
                    if (footer[8 + i] != Magic[i]) return false;
                }
                long off = BitConverter.ToInt64(footer, 0);
                if (off <= 0 || off >= fi.Length - 16) return false;
                payloadOffset = off;
                payloadLength = (fi.Length - 16) - off;
                return true;
            }
        }
    }

    internal static class SystemIntegration
    {
        public const string AppName = "宿伴 Soulband";
        public const string AppVersion = "0.8.2";
        public const string UninstallRegKey = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\Soulband";
        public const string RunRegKey = @"Software\Microsoft\Windows\CurrentVersion\Run";

        public static void CreateShortcut(string lnkPath, string targetPath, string arguments, string workingDir, string iconLocation, string description)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(lnkPath));
            Type shellType = Type.GetTypeFromProgID("WScript.Shell");
            dynamic shell = Activator.CreateInstance(shellType);
            try
            {
                dynamic shortcut = shell.CreateShortcut(lnkPath);
                shortcut.TargetPath = targetPath;
                if (!string.IsNullOrEmpty(arguments)) shortcut.Arguments = arguments;
                shortcut.WorkingDirectory = workingDir;
                if (!string.IsNullOrEmpty(iconLocation)) shortcut.IconLocation = iconLocation;
                if (!string.IsNullOrEmpty(description)) shortcut.Description = description;
                shortcut.Save();
            }
            finally
            {
                if (shell != null) Marshal.FinalReleaseComObject(shell);
            }
        }

        public static void WriteUninstallRegistry(string installDir, long totalBytes)
        {
            using (var key = Registry.CurrentUser.CreateSubKey(UninstallRegKey))
            {
                string exePath = Path.Combine(installDir, "Soulband.exe");
                string uninstPath = Path.Combine(installDir, "Uninstall.exe");
                key.SetValue("DisplayName", AppName);
                key.SetValue("DisplayVersion", AppVersion);
                key.SetValue("Publisher", AppName);
                key.SetValue("DisplayIcon", exePath + ",0");
                key.SetValue("InstallLocation", installDir);
                key.SetValue("UninstallString", "\"" + uninstPath + "\" --uninstall");
                key.SetValue("QuietUninstallString", "\"" + uninstPath + "\" --uninstall --silent");
                key.SetValue("URLInfoAbout", "https://github.com/ckk827/Xu-Jin-niubi");
                key.SetValue("EstimatedSize", (int)Math.Max(1, totalBytes / 1024), RegistryValueKind.DWord);
                key.SetValue("NoModify", 1, RegistryValueKind.DWord);
                key.SetValue("NoRepair", 1, RegistryValueKind.DWord);
            }
        }

        public static void SetAutoStart(string installDir, bool enabled)
        {
            using (var key = Registry.CurrentUser.CreateSubKey(RunRegKey))
            {
                if (enabled)
                    key.SetValue("SoulbandDesktop", "\"" + Path.Combine(installDir, "Soulband.exe") + "\"");
                else
                    key.DeleteValue("SoulbandDesktop", false);
            }
        }

        public static void CleanUninstallRegistryAndShortcuts(string installDir)
        {
            try { Registry.CurrentUser.DeleteSubKeyTree(UninstallRegKey, false); } catch { }
            try
            {
                using (var key = Registry.CurrentUser.OpenSubKey(RunRegKey, true))
                {
                    if (key != null) key.DeleteValue("SoulbandDesktop", false);
                }
            }
            catch { }

            string desktop = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
            foreach (string name in new[] { AppName + ".lnk", AppName + " · 开发者版.lnk" })
            {
                try { File.Delete(Path.Combine(desktop, name)); } catch { }
            }

            string startPrograms = Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.Programs),
                AppName
            );
            try { if (Directory.Exists(startPrograms)) Directory.Delete(startPrograms, true); } catch { }
        }

        public static string GetInstalledLocationFromRegistry()
        {
            try
            {
                using (var key = Registry.CurrentUser.OpenSubKey(UninstallRegKey))
                {
                    if (key != null)
                    {
                        var loc = key.GetValue("InstallLocation") as string;
                        if (!string.IsNullOrWhiteSpace(loc)) return loc;
                    }
                }
            }
            catch { }
            return null;
        }
    }

    internal static class CoreInstaller
    {
        public static readonly string[] FriendlyTips = new[]
        {
            "正在为奶蛙布置桌面小屋…",
            "正在准备寝室公约与定时广播…",
            "正在整理奶家伙伴的互动道具…",
            "正在配置本地与云端双存档…",
            "正在创建桌面与开始菜单快捷方式…"
        };

        public static void RunInstall(
            string selfExe,
            string installDir,
            bool createDesktop,
            bool createDev,
            bool autoStart,
            bool createStartMenu,
            Action<int, string, string> progress)
        {
            long payloadOffset, payloadLength;
            if (!PayloadReader.TryFindPayload(selfExe, out payloadOffset, out payloadLength))
            {
                throw new InvalidOperationException("安装包载荷数据缺失或已损坏，请重新获取完整安装包。");
            }

            Directory.CreateDirectory(installDir);
            long totalExtractedBytes = 0;

            using (var fs = new FileStream(selfExe, FileMode.Open, FileAccess.Read, FileShare.Read))
            using (var sub = new SubStream(fs, payloadOffset, payloadLength))
            using (var zip = new ZipArchive(sub, ZipArchiveMode.Read))
            {
                int totalEntries = Math.Max(1, zip.Entries.Count);
                int done = 0;
                int lastPct = -1;

                foreach (var entry in zip.Entries)
                {
                    done++;
                    string rel = entry.FullName.Replace('/', '\\');
                    if (rel.StartsWith("Soulband\\", StringComparison.OrdinalIgnoreCase))
                        rel = rel.Substring("Soulband\\".Length);
                    if (string.IsNullOrEmpty(rel)) continue;

                    string fullDest = Path.Combine(installDir, rel);
                    if (entry.FullName.EndsWith("/"))
                    {
                        Directory.CreateDirectory(fullDest);
                    }
                    else
                    {
                        Directory.CreateDirectory(Path.GetDirectoryName(fullDest));
                        entry.ExtractToFile(fullDest, true);
                        totalExtractedBytes += entry.Length;
                    }

                    int pct = Math.Min(92, (int)(done * 92L / totalEntries));
                    if (pct != lastPct)
                    {
                        lastPct = pct;
                        string tip = FriendlyTips[Math.Min(FriendlyTips.Length - 2, pct / 24)];
                        if (progress != null) progress(pct, tip, "正在释放文件 " + done + " / " + totalEntries);
                    }
                }
            }

            File.WriteAllText(Path.Combine(installDir, ".installed"), "installed\r\n", Encoding.ASCII);

            if (progress != null) progress(95, FriendlyTips[4], "正在生成卸载程序…");
            string uninstExe = Path.Combine(installDir, "Uninstall.exe");
            using (var src = new FileStream(selfExe, FileMode.Open, FileAccess.Read, FileShare.Read))
            using (var dst = new FileStream(uninstExe, FileMode.Create, FileAccess.Write, FileShare.None))
            {
                byte[] buf = new byte[65536];
                long left = payloadOffset;
                while (left > 0)
                {
                    int n = src.Read(buf, 0, (int)Math.Min(buf.Length, left));
                    if (n <= 0) break;
                    dst.Write(buf, 0, n);
                    left -= n;
                }
            }

            if (progress != null) progress(98, FriendlyTips[4], "正在写入快捷方式与系统信息…");
            string mainExe = Path.Combine(installDir, "Soulband.exe");
            string iconLoc = mainExe + ",0";

            // Always place an intuitive one-click Chinese uninstall shortcut right inside the install folder.
            SystemIntegration.CreateShortcut(
                Path.Combine(installDir, "一键卸载 " + SystemIntegration.AppName + ".lnk"),
                uninstExe, "--uninstall", installDir, iconLoc, "一键卸载 宿伴 Soulband"
            );

            if (createStartMenu)
            {
                string startDir = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.Programs),
                    SystemIntegration.AppName
                );
                SystemIntegration.CreateShortcut(
                    Path.Combine(startDir, SystemIntegration.AppName + ".lnk"),
                    mainExe, "", installDir, iconLoc, "启动 宿伴 Soulband"
                );
                SystemIntegration.CreateShortcut(
                    Path.Combine(startDir, SystemIntegration.AppName + " · 开发者版.lnk"),
                    mainExe, "--developer", installDir, iconLoc, "启动 宿伴 Soulband（开发者体验版）"
                );
                SystemIntegration.CreateShortcut(
                    Path.Combine(startDir, "使用说明.lnk"),
                    Path.Combine(installDir, "使用说明.txt"), "", installDir, null, "查看宿伴使用说明"
                );
                SystemIntegration.CreateShortcut(
                    Path.Combine(startDir, "卸载 " + SystemIntegration.AppName + ".lnk"),
                    uninstExe, "--uninstall", installDir, iconLoc, "卸载 宿伴 Soulband"
                );
            }

            if (createDesktop)
            {
                string desktop = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
                SystemIntegration.CreateShortcut(
                    Path.Combine(desktop, SystemIntegration.AppName + ".lnk"),
                    mainExe, "", installDir, iconLoc, "启动 宿伴 Soulband"
                );
                if (createDev)
                {
                    SystemIntegration.CreateShortcut(
                        Path.Combine(desktop, SystemIntegration.AppName + " · 开发者版.lnk"),
                        mainExe, "--developer", installDir, iconLoc, "启动 宿伴 Soulband（开发者版）"
                    );
                }
            }

            SystemIntegration.SetAutoStart(installDir, autoStart);
            SystemIntegration.WriteUninstallRegistry(installDir, totalExtractedBytes);
            if (progress != null) progress(100, "安装完成，奶蛙已就位！", "全部组件已准备就绪");
        }

        private static void StopRunningAppProcesses(string installDir)
        {
            if (string.IsNullOrWhiteSpace(installDir)) return;
            string normDir = Path.GetFullPath(installDir).TrimEnd('\\') + "\\";
            int selfPid = Process.GetCurrentProcess().Id;
            string[] names = new[] { "Soulband", "python", "pythonw", "QtWebEngineProcess" };
            foreach (string name in names)
            {
                Process[] procs;
                try { procs = Process.GetProcessesByName(name); } catch { continue; }
                foreach (Process p in procs)
                {
                    try
                    {
                        if (p.Id == selfPid) continue;
                        string exe = p.MainModule != null ? p.MainModule.FileName : null;
                        if (string.IsNullOrEmpty(exe)) continue;
                        if (Path.GetFullPath(exe).StartsWith(normDir, StringComparison.OrdinalIgnoreCase))
                        {
                            try { p.CloseMainWindow(); } catch { }
                            if (!p.WaitForExit(1200))
                            {
                                try { p.Kill(); p.WaitForExit(2000); } catch { }
                            }
                        }
                    }
                    catch { }
                    finally { try { p.Dispose(); } catch { } }
                }
            }
        }

        public static void RunUninstall(string installDir, bool removeUserData, Action<int, string> progress)
        {
            if (progress != null) progress(12, "正在关闭运行中的宿伴进程…");
            StopRunningAppProcesses(installDir);

            if (progress != null) progress(25, "正在移除快捷方式与系统注册信息…");
            SystemIntegration.CleanUninstallRegistryAndShortcuts(installDir);

            if (removeUserData)
            {
                if (progress != null) progress(45, "正在清理本机寝室与宠物存档…");
                string dataDir = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                    "Soulband"
                );
                try { if (Directory.Exists(dataDir)) Directory.Delete(dataDir, true); } catch { }
            }

            if (progress != null) progress(70, "正在移除程序文件…");
            if (Directory.Exists(installDir))
            {
                string selfPath = Path.GetFullPath(Assembly.GetExecutingAssembly().Location);
                foreach (string sub in Directory.GetDirectories(installDir))
                {
                    try { Directory.Delete(sub, true); } catch { }
                }
                foreach (string file in Directory.GetFiles(installDir))
                {
                    if (string.Equals(Path.GetFullPath(file), selfPath, StringComparison.OrdinalIgnoreCase))
                        continue;
                    try { File.Delete(file); } catch { }
                }
            }

            if (progress != null) progress(100, "卸载完成");

            try
            {
                string cmdArgs = "/c ping 127.0.0.1 -n 3 > nul & rd /s /q \"" + installDir + "\"";
                Process.Start(new ProcessStartInfo
                {
                    FileName = "cmd.exe",
                    Arguments = cmdArgs,
                    UseShellExecute = false,
                    CreateNoWindow = true,
                    WindowStyle = ProcessWindowStyle.Hidden
                });
            }
            catch { }
        }
    }

    public static class Program
    {
        private const string WindowXaml = @"
<Window xmlns='http://schemas.microsoft.com/winfx/2006/xaml/presentation'
        xmlns:x='http://schemas.microsoft.com/winfx/2006/xaml'
        Title='宿伴 Soulband'
        Width='576' SizeToContent='Height'
        WindowStartupLocation='CenterScreen'
        WindowStyle='None'
        AllowsTransparency='True'
        Background='Transparent'
        ResizeMode='NoResize'
        UseLayoutRounding='True'
        SnapsToDevicePixels='True'
        TextOptions.TextFormattingMode='Display'
        TextOptions.TextRenderingMode='ClearType'
        FontFamily='Microsoft YaHei UI, Segoe UI'>
  <Window.Resources>
    <Style x:Key='MilkCheckBox' TargetType='CheckBox'>
      <Setter Property='Foreground' Value='#28433B'/>
      <Setter Property='FontSize' Value='12.5'/>
      <Setter Property='Cursor' Value='Hand'/>
      <Setter Property='VerticalContentAlignment' Value='Center'/>
      <Setter Property='Template'>
        <Setter.Value>
          <ControlTemplate TargetType='CheckBox'>
            <StackPanel Orientation='Horizontal' VerticalAlignment='Center'>
              <Border x:Name='Box' Width='17' Height='17' CornerRadius='5'
                      Background='#FFFFFF' BorderBrush='#C2D4C8' BorderThickness='1.2'
                      Margin='0,0,8,0' VerticalAlignment='Center'>
                <Path x:Name='CheckMark' Data='M3.5,8.5 L7,12 L13,4.5'
                      Stroke='White' StrokeThickness='2' StrokeStartLineCap='Round'
                      StrokeEndLineCap='Round' StrokeLineJoin='Round' Visibility='Collapsed'/>
              </Border>
              <ContentPresenter VerticalAlignment='Center'/>
            </StackPanel>
            <ControlTemplate.Triggers>
              <Trigger Property='IsChecked' Value='True'>
                <Setter TargetName='Box' Property='Background' Value='#21594C'/>
                <Setter TargetName='Box' Property='BorderBrush' Value='#21594C'/>
                <Setter TargetName='CheckMark' Property='Visibility' Value='Visible'/>
              </Trigger>
              <Trigger Property='IsMouseOver' Value='True'>
                <Setter TargetName='Box' Property='BorderBrush' Value='#21594C'/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>

    <Style x:Key='PrimaryButton' TargetType='Button'>
      <Setter Property='Background' Value='#21594C'/>
      <Setter Property='Foreground' Value='#FFFFFF'/>
      <Setter Property='FontSize' Value='15'/>
      <Setter Property='FontWeight' Value='SemiBold'/>
      <Setter Property='Padding' Value='36,12'/>
      <Setter Property='Cursor' Value='Hand'/>
      <Setter Property='BorderThickness' Value='0'/>
      <Setter Property='Template'>
        <Setter.Value>
          <ControlTemplate TargetType='Button'>
            <Border x:Name='Bd' Background='{TemplateBinding Background}' CornerRadius='22'
                    Padding='{TemplateBinding Padding}'>
              <ContentPresenter HorizontalAlignment='Center' VerticalAlignment='Center'/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property='IsMouseOver' Value='True'>
                <Setter TargetName='Bd' Property='Background' Value='#18493D'/>
              </Trigger>
              <Trigger Property='IsPressed' Value='True'>
                <Setter TargetName='Bd' Property='Background' Value='#12382F'/>
              </Trigger>
              <Trigger Property='IsEnabled' Value='False'>
                <Setter TargetName='Bd' Property='Opacity' Value='0.5'/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>

    <Style x:Key='WarmButton' TargetType='Button' BasedOn='{StaticResource PrimaryButton}'>
      <Setter Property='Background' Value='#FFDE78'/>
      <Setter Property='Foreground' Value='#174435'/>
      <Setter Property='Template'>
        <Setter.Value>
          <ControlTemplate TargetType='Button'>
            <Border x:Name='Bd' Background='{TemplateBinding Background}' CornerRadius='22'
                    Padding='{TemplateBinding Padding}'>
              <ContentPresenter HorizontalAlignment='Center' VerticalAlignment='Center'/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property='IsMouseOver' Value='True'>
                <Setter TargetName='Bd' Property='Background' Value='#FFD14D'/>
              </Trigger>
              <Trigger Property='IsPressed' Value='True'>
                <Setter TargetName='Bd' Property='Background' Value='#F3BE2B'/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>

    <Style x:Key='SoftButton' TargetType='Button'>
      <Setter Property='Background' Value='#EAF4EE'/>
      <Setter Property='Foreground' Value='#1E5345'/>
      <Setter Property='FontSize' Value='12.5'/>
      <Setter Property='FontWeight' Value='SemiBold'/>
      <Setter Property='Padding' Value='14,7'/>
      <Setter Property='Cursor' Value='Hand'/>
      <Setter Property='BorderThickness' Value='0'/>
      <Setter Property='Template'>
        <Setter.Value>
          <ControlTemplate TargetType='Button'>
            <Border x:Name='Bd' Background='{TemplateBinding Background}' CornerRadius='10'
                    Padding='{TemplateBinding Padding}'>
              <ContentPresenter HorizontalAlignment='Center' VerticalAlignment='Center'/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property='IsMouseOver' Value='True'>
                <Setter TargetName='Bd' Property='Background' Value='#DAEBE0'/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>

    <Style x:Key='LinkButton' TargetType='Button'>
      <Setter Property='Background' Value='Transparent'/>
      <Setter Property='Foreground' Value='#4A6D60'/>
      <Setter Property='FontSize' Value='12.5'/>
      <Setter Property='Cursor' Value='Hand'/>
      <Setter Property='BorderThickness' Value='0'/>
      <Setter Property='Padding' Value='6,4'/>
      <Setter Property='Template'>
        <Setter.Value>
          <ControlTemplate TargetType='Button'>
            <Border x:Name='Bd' Background='{TemplateBinding Background}' CornerRadius='8' Padding='{TemplateBinding Padding}'>
              <ContentPresenter HorizontalAlignment='Center' VerticalAlignment='Center'/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property='IsMouseOver' Value='True'>
                <Setter TargetName='Bd' Property='Background' Value='#EEF4EC'/>
                <Setter Property='Foreground' Value='#1C4D3F'/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>

    <Style x:Key='DangerButton' TargetType='Button' BasedOn='{StaticResource PrimaryButton}'>
      <Setter Property='Background' Value='#C8513A'/>
      <Setter Property='Foreground' Value='White'/>
      <Setter Property='Padding' Value='26,10'/>
      <Setter Property='Template'>
        <Setter.Value>
          <ControlTemplate TargetType='Button'>
            <Border x:Name='Bd' Background='{TemplateBinding Background}' CornerRadius='20'
                    Padding='{TemplateBinding Padding}'>
              <ContentPresenter HorizontalAlignment='Center' VerticalAlignment='Center'/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property='IsMouseOver' Value='True'>
                <Setter TargetName='Bd' Property='Background' Value='#AA3F2A'/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>

    <Style x:Key='WinIconBtn' TargetType='Button'>
      <Setter Property='Width' Value='28'/>
      <Setter Property='Height' Value='28'/>
      <Setter Property='Foreground' Value='#587368'/>
      <Setter Property='Background' Value='Transparent'/>
      <Setter Property='FontSize' Value='12'/>
      <Setter Property='Cursor' Value='Hand'/>
      <Setter Property='BorderThickness' Value='0'/>
      <Setter Property='Template'>
        <Setter.Value>
          <ControlTemplate TargetType='Button'>
            <Border x:Name='Bd' Background='{TemplateBinding Background}' CornerRadius='14'>
              <ContentPresenter HorizontalAlignment='Center' VerticalAlignment='Center'/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property='IsMouseOver' Value='True'>
                <Setter TargetName='Bd' Property='Background' Value='#EAF2EC'/>
                <Setter Property='Foreground' Value='#1C4D3F'/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>
  </Window.Resources>

  <!-- Separate shadow sibling layer so the content Border is NEVER bitmap-cached/blurred! -->
  <Grid Margin='16'>
    <Border CornerRadius='24' Background='#FAF9F3'>
      <Border.Effect>
        <DropShadowEffect BlurRadius='22' ShadowDepth='5' Direction='270' Opacity='0.16' Color='#1B3D32'/>
      </Border.Effect>
    </Border>

    <Border CornerRadius='24' Background='#FAF9F3' BorderBrush='#E4E8DD' BorderThickness='1' ClipToBounds='True'>
      <StackPanel>
        <!-- Crisp minimal top bar (draggable) -->
        <Grid x:Name='DragHeader' Height='50' Background='Transparent'>
          <StackPanel Orientation='Horizontal' VerticalAlignment='Center' Margin='22,0,0,0'>
            <Border Background='#E6F3EA' CornerRadius='8' Padding='8,3' Margin='0,0,7,0'>
              <TextBlock Text='宿伴 Soulband' Foreground='#1E5546' FontSize='12' FontWeight='SemiBold'/>
            </Border>
            <Border Background='#FFF2C6' CornerRadius='8' Padding='7,3'>
              <TextBlock Text='v0.8.2' Foreground='#7A5A17' FontSize='11.5' FontWeight='SemiBold'/>
            </Border>
          </StackPanel>
          <StackPanel Orientation='Horizontal' HorizontalAlignment='Right' VerticalAlignment='Center' Margin='0,0,14,0'>
            <Button x:Name='BtnMin' Content='—' Style='{StaticResource WinIconBtn}' Margin='0,0,4,0' ToolTip='最小化'/>
            <Button x:Name='BtnClose' Content='✕' Style='{StaticResource WinIconBtn}' ToolTip='关闭'/>
          </StackPanel>
        </Grid>

        <!-- Fresh pastel-mint frog spotlight -->
        <Grid Margin='26,2,26,0'>
          <StackPanel HorizontalAlignment='Center'>
            <Grid Width='136' Height='136' HorizontalAlignment='Center'>
              <Ellipse Width='132' Height='132' HorizontalAlignment='Center' VerticalAlignment='Center'>
                <Ellipse.Fill>
                  <LinearGradientBrush StartPoint='0,0' EndPoint='1,1'>
                    <GradientStop Color='#E7F5EC' Offset='0'/>
                    <GradientStop Color='#D5ECDD' Offset='1'/>
                  </LinearGradientBrush>
                </Ellipse.Fill>
              </Ellipse>
              <!-- Crisp golden sparkles -->
              <Path Fill='#F2C75C' Data='M116,18 Q116,24 122,24 Q116,24 116,30 Q116,24 110,24 Q116,24 116,18 Z'/>
              <Ellipse Width='6' Height='6' HorizontalAlignment='Left' VerticalAlignment='Top' Margin='12,30,0,0' Fill='#F5D275'/>
              <Image x:Name='HeroFrog' Width='116' Height='116' HorizontalAlignment='Center' VerticalAlignment='Center'
                     Stretch='Uniform' RenderOptions.BitmapScalingMode='HighQuality'/>
            </Grid>

            <TextBlock x:Name='HeroTitle' Text='宿伴 Soulband'
                       HorizontalAlignment='Center' Foreground='#194538' FontSize='22' FontWeight='Bold' Margin='0,14,0,0'/>
            <TextBlock x:Name='HeroSub' Text='寝室里的温柔 AI 伴侣与桌面宠物'
                       HorizontalAlignment='Center' Foreground='#60786E' FontSize='13' Margin='0,6,0,0'/>
          </StackPanel>
        </Grid>

        <!-- Dynamic Views -->
        <Grid Margin='28,22,28,24'>
          <!-- VIEW 1: Fresh Minimal Welcome -->
          <StackPanel x:Name='ViewWelcome' Visibility='Visible'>
            <Button x:Name='BtnInstall' Content='一键安装' Style='{StaticResource PrimaryButton}'
                    HorizontalAlignment='Center' MinWidth='216'/>

            <StackPanel Orientation='Horizontal' HorizontalAlignment='Center' Margin='0,14,0,0'>
              <TextBlock x:Name='TxtShortPath' Text='安装至 LocalAppData\Programs\Soulband'
                         Foreground='#7A8D83' FontSize='12' VerticalAlignment='Center' Margin='0,0,6,0'/>
              <Button x:Name='BtnToggleOptions' Content='自定义选项 ▾' Style='{StaticResource LinkButton}'/>
            </StackPanel>

            <!-- Collapsible clean white options card -->
            <Border x:Name='OptionsCard' Visibility='Collapsed' Background='#FFFFFF'
                    CornerRadius='16' BorderBrush='#E7EBE1' BorderThickness='1'
                    Padding='18,16' Margin='0,14,0,0'>
              <StackPanel>
                <DockPanel Margin='0,0,0,8'>
                  <TextBlock Text='安装位置' FontSize='13' FontWeight='SemiBold' Foreground='#1E4439'/>
                  <TextBlock x:Name='TxtDiskSpace' DockPanel.Dock='Right' HorizontalAlignment='Right'
                             Text='约需 850 MB' FontSize='11.5' Foreground='#788B81' VerticalAlignment='Center'/>
                </DockPanel>
                <Grid Margin='0,0,0,14'>
                  <Grid.ColumnDefinitions>
                    <ColumnDefinition Width='*'/>
                    <ColumnDefinition Width='8'/>
                    <ColumnDefinition Width='Auto'/>
                  </Grid.ColumnDefinitions>
                  <Border Grid.Column='0' Background='#FAF9F3' BorderBrush='#DCE2D8' BorderThickness='1' CornerRadius='10' Padding='10,6'>
                    <TextBox x:Name='TxtInstallDir' Background='Transparent' BorderThickness='0'
                             Foreground='#243D36' FontSize='12.5' VerticalAlignment='Center'/>
                  </Border>
                  <Button x:Name='BtnBrowse' Grid.Column='2' Content='更改' Style='{StaticResource SoftButton}'/>
                </Grid>

                <WrapPanel Orientation='Horizontal'>
                  <CheckBox x:Name='ChkDesktop' Content='桌面快捷方式' IsChecked='True' Style='{StaticResource MilkCheckBox}' Margin='0,0,18,8'/>
                  <CheckBox x:Name='ChkDevShortcut' Content='开发者版快捷方式' IsChecked='False' Style='{StaticResource MilkCheckBox}' Margin='0,0,18,8'/>
                  <CheckBox x:Name='ChkAutoStart' Content='开机自启' IsChecked='False' Style='{StaticResource MilkCheckBox}' Margin='0,0,0,8'/>
                </WrapPanel>
                <TextBlock Text='存档独立保存在 %LOCALAPPDATA%\Soulband，覆盖升级不丢数据'
                           FontSize='11.5' Foreground='#86978D' Margin='0,4,0,0'/>
              </StackPanel>
            </Border>
          </StackPanel>

          <!-- VIEW 2: Crisp Progress -->
          <Border x:Name='ViewProgress' Visibility='Collapsed' Background='#FFFFFF'
                  CornerRadius='18' BorderBrush='#E7EBE1' BorderThickness='1' Padding='22,20'>
            <StackPanel>
              <DockPanel Margin='0,0,0,12'>
                <TextBlock x:Name='TxtProgressTitle' Text='正在为奶蛙布置桌面小屋…'
                           FontSize='14.5' FontWeight='SemiBold' Foreground='#1B473A' VerticalAlignment='Center'/>
                <TextBlock x:Name='TxtPercent' DockPanel.Dock='Right' HorizontalAlignment='Right'
                           Text='0%' FontSize='16' FontWeight='Bold' Foreground='#21594C'/>
              </DockPanel>
              <Border Height='10' CornerRadius='5' Background='#EFF1E8' ClipToBounds='True'>
                <Border x:Name='ProgressFill' HorizontalAlignment='Left' Width='0' CornerRadius='5'>
                  <Border.Background>
                    <LinearGradientBrush StartPoint='0,0' EndPoint='1,0'>
                      <GradientStop Color='#7EC7A4' Offset='0'/>
                      <GradientStop Color='#21594C' Offset='1'/>
                    </LinearGradientBrush>
                  </Border.Background>
                </Border>
              </Border>
              <TextBlock x:Name='TxtProgressDetail' Text='正在准备安装文件…'
                         FontSize='12' Foreground='#72857B' Margin='0,10,0,0'/>
            </StackPanel>
          </Border>

          <!-- VIEW 3: Fresh Complete -->
          <StackPanel x:Name='ViewComplete' Visibility='Collapsed' HorizontalAlignment='Center'>
            <CheckBox x:Name='ChkLaunchNow' Content='立即启动 宿伴 Soulband' IsChecked='True'
                      Style='{StaticResource MilkCheckBox}' HorizontalAlignment='Center' Margin='0,0,0,16'/>
            <Button x:Name='BtnFinish' Content='完成并启动' Style='{StaticResource WarmButton}'
                    HorizontalAlignment='Center' MinWidth='208'/>
            <TextBlock x:Name='TxtInstalledPath' HorizontalAlignment='Center' FontSize='11.5'
                       Foreground='#819389' Margin='0,12,0,0' TextTrimming='CharacterEllipsis' MaxWidth='440'/>
          </StackPanel>

          <!-- VIEW 4: Fresh Uninstall -->
          <Border x:Name='ViewUninstall' Visibility='Collapsed' Background='#FFFFFF'
                  CornerRadius='18' BorderBrush='#E7EBE1' BorderThickness='1' Padding='22,18'>
            <StackPanel>
              <TextBlock x:Name='TxtUninstallDir' Text='安装目录：' FontSize='12' Foreground='#657A70'
                         TextWrapping='Wrap' Margin='0,0,0,14'/>
              <CheckBox x:Name='ChkDeleteData' Content='同时删除本机寝室与宠物存档（默认保留）'
                        IsChecked='False' Style='{StaticResource MilkCheckBox}' Margin='0,0,0,18'/>
              <StackPanel Orientation='Horizontal' HorizontalAlignment='Right'>
                <Button x:Name='BtnCancelUninstall' Content='取消' Style='{StaticResource SoftButton}' MinWidth='82' Margin='0,0,10,0'/>
                <Button x:Name='BtnConfirmUninstall' Content='确认卸载' Style='{StaticResource DangerButton}' MinWidth='112'/>
              </StackPanel>
            </StackPanel>
          </Border>
        </Grid>
      </StackPanel>
    </Border>
  </Grid>
</Window>";

        private static BitmapImage LoadEmbeddedImage(string resourceName)
        {
            var asm = Assembly.GetExecutingAssembly();
            using (var s = asm.GetManifestResourceStream(resourceName))
            {
                if (s == null) return null;
                var bmp = new BitmapImage();
                bmp.BeginInit();
                bmp.CacheOption = BitmapCacheOption.OnLoad;
                bmp.StreamSource = s;
                bmp.EndInit();
                bmp.Freeze();
                return bmp;
            }
        }

        private static string FormatDiskSpace(string path)
        {
            try
            {
                string root = Path.GetPathRoot(Path.GetFullPath(path));
                if (!string.IsNullOrEmpty(root))
                {
                    var di = new DriveInfo(root);
                    double gb = di.AvailableFreeSpace / (1024.0 * 1024.0 * 1024.0);
                    return string.Format("约需 850 MB · 剩余 {0:0.1} GB", gb);
                }
            }
            catch { }
            return "约需 850 MB";
        }

        private static string FormatShortPath(string path)
        {
            if (string.IsNullOrWhiteSpace(path)) return "";
            if (path.Length <= 34) return "安装至 " + path;
            return "安装至 …" + path.Substring(path.Length - 28);
        }

        [STAThread]
        public static int Main(string[] args)
        {
            NativeDpi.EnableCrispHighDpi();

            bool silent = false;
            bool uninstall = false;
            bool noIcons = false;
            bool removeData = false;
            string customDir = null;
            string previewPage = null;
            string screenshotOut = null;

            foreach (string raw in args)
            {
                string a = raw.Trim();
                if (a.Equals("--silent", StringComparison.OrdinalIgnoreCase) || a.Equals("/VERYSILENT", StringComparison.OrdinalIgnoreCase) || a.Equals("/S", StringComparison.OrdinalIgnoreCase))
                    silent = true;
                else if (a.Equals("--uninstall", StringComparison.OrdinalIgnoreCase))
                    uninstall = true;
                else if (a.Equals("--no-icons", StringComparison.OrdinalIgnoreCase) || a.Equals("/NOICONS", StringComparison.OrdinalIgnoreCase))
                    noIcons = true;
                else if (a.Equals("--remove-data", StringComparison.OrdinalIgnoreCase))
                    removeData = true;
                else if (a.StartsWith("--dir=", StringComparison.OrdinalIgnoreCase))
                    customDir = a.Substring(6).Trim('"');
                else if (a.StartsWith("/DIR=", StringComparison.OrdinalIgnoreCase))
                    customDir = a.Substring(5).Trim('"');
                else if (a.StartsWith("--preview=", StringComparison.OrdinalIgnoreCase))
                    previewPage = a.Substring(10).ToLowerInvariant();
                else if (a.StartsWith("--screenshot=", StringComparison.OrdinalIgnoreCase))
                    screenshotOut = a.Substring(13).Trim('"');
            }

            string selfExe = Assembly.GetExecutingAssembly().Location;
            if (!uninstall && string.IsNullOrEmpty(previewPage))
            {
                string selfName = Path.GetFileName(selfExe) ?? "";
                long tmpOff, tmpLen;
                bool hasPayload = PayloadReader.TryFindPayload(selfExe, out tmpOff, out tmpLen);
                if (selfName.IndexOf("uninstall", StringComparison.OrdinalIgnoreCase) >= 0
                    || selfName.IndexOf("卸载", StringComparison.OrdinalIgnoreCase) >= 0
                    || !hasPayload)
                {
                    uninstall = true;
                }
            }
            string defaultDir = SystemIntegration.GetInstalledLocationFromRegistry();
            if (string.IsNullOrWhiteSpace(defaultDir))
            {
                defaultDir = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                    "Programs",
                    "Soulband"
                );
            }
            if (!string.IsNullOrWhiteSpace(customDir)) defaultDir = customDir;

            if (silent)
            {
                try
                {
                    if (uninstall)
                    {
                        string target = !string.IsNullOrWhiteSpace(customDir) ? customDir : Path.GetDirectoryName(selfExe);
                        CoreInstaller.RunUninstall(target, removeData, null);
                    }
                    else
                    {
                        CoreInstaller.RunInstall(selfExe, defaultDir, !noIcons, false, false, !noIcons, null);
                    }
                    return 0;
                }
                catch (Exception ex)
                {
                    Console.Error.WriteLine(ex.ToString());
                    return 1;
                }
            }

            var app = new Application();
            var win = (Window)XamlReader.Parse(WindowXaml);

            var heroFrog = (Image)win.FindName("HeroFrog");
            var dragHeader = (Grid)win.FindName("DragHeader");
            var heroTitle = (TextBlock)win.FindName("HeroTitle");
            var heroSub = (TextBlock)win.FindName("HeroSub");
            var btnMin = (Button)win.FindName("BtnMin");
            var btnClose = (Button)win.FindName("BtnClose");

            var viewWelcome = (StackPanel)win.FindName("ViewWelcome");
            var viewProgress = (Border)win.FindName("ViewProgress");
            var viewComplete = (StackPanel)win.FindName("ViewComplete");
            var viewUninstall = (Border)win.FindName("ViewUninstall");

            var optionsCard = (Border)win.FindName("OptionsCard");
            var btnToggleOptions = (Button)win.FindName("BtnToggleOptions");
            var txtShortPath = (TextBlock)win.FindName("TxtShortPath");
            var txtInstallDir = (TextBox)win.FindName("TxtInstallDir");
            var txtDiskSpace = (TextBlock)win.FindName("TxtDiskSpace");
            var btnBrowse = (Button)win.FindName("BtnBrowse");
            var chkDesktop = (CheckBox)win.FindName("ChkDesktop");
            var chkDevShortcut = (CheckBox)win.FindName("ChkDevShortcut");
            var chkAutoStart = (CheckBox)win.FindName("ChkAutoStart");
            var btnInstall = (Button)win.FindName("BtnInstall");

            var txtProgressTitle = (TextBlock)win.FindName("TxtProgressTitle");
            var txtPercent = (TextBlock)win.FindName("TxtPercent");
            var progressFill = (Border)win.FindName("ProgressFill");
            var txtProgressDetail = (TextBlock)win.FindName("TxtProgressDetail");

            var chkLaunchNow = (CheckBox)win.FindName("ChkLaunchNow");
            var txtInstalledPath = (TextBlock)win.FindName("TxtInstalledPath");
            var btnFinish = (Button)win.FindName("BtnFinish");

            var txtUninstallDir = (TextBlock)win.FindName("TxtUninstallDir");
            var chkDeleteData = (CheckBox)win.FindName("ChkDeleteData");
            var btnCancelUninstall = (Button)win.FindName("BtnCancelUninstall");
            var btnConfirmUninstall = (Button)win.FindName("BtnConfirmUninstall");

            heroFrog.Source = LoadEmbeddedImage("frog.png");
            txtInstallDir.Text = defaultDir;
            txtDiskSpace.Text = FormatDiskSpace(defaultDir);
            txtShortPath.Text = FormatShortPath(defaultDir);

            bool busy = false;
            string installedFinalDir = defaultDir;

            dragHeader.MouseLeftButtonDown += (s, e) =>
            {
                if (e.ButtonState == MouseButtonState.Pressed) win.DragMove();
            };
            btnMin.Click += (s, e) => win.WindowState = WindowState.Minimized;
            btnClose.Click += (s, e) => { if (!busy) win.Close(); };

            btnToggleOptions.Click += (s, e) =>
            {
                bool show = optionsCard.Visibility != Visibility.Visible;
                optionsCard.Visibility = show ? Visibility.Visible : Visibility.Collapsed;
                btnToggleOptions.Content = show ? "收起选项 ▴" : "自定义选项 ▾";
            };

            txtInstallDir.TextChanged += (s, e) =>
            {
                txtDiskSpace.Text = FormatDiskSpace(txtInstallDir.Text);
                txtShortPath.Text = FormatShortPath(txtInstallDir.Text);
            };

            btnBrowse.Click += (s, e) =>
            {
                using (var dlg = new WinForms.FolderBrowserDialog())
                {
                    dlg.Description = "选择 宿伴 Soulband 的安装文件夹";
                    dlg.SelectedPath = Directory.Exists(txtInstallDir.Text) ? txtInstallDir.Text : Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles);
                    if (dlg.ShowDialog() == WinForms.DialogResult.OK && !string.IsNullOrWhiteSpace(dlg.SelectedPath))
                    {
                        string chosen = dlg.SelectedPath;
                        if (!chosen.EndsWith("Soulband", StringComparison.OrdinalIgnoreCase))
                            chosen = Path.Combine(chosen, "Soulband");
                        txtInstallDir.Text = chosen;
                    }
                }
            };

            Action<UIElement> showView = target =>
            {
                viewWelcome.Visibility = target == viewWelcome ? Visibility.Visible : Visibility.Collapsed;
                viewProgress.Visibility = target == viewProgress ? Visibility.Visible : Visibility.Collapsed;
                viewComplete.Visibility = target == viewComplete ? Visibility.Visible : Visibility.Collapsed;
                viewUninstall.Visibility = target == viewUninstall ? Visibility.Visible : Visibility.Collapsed;
            };

            Action<int, string, string> updateProgress = (pct, title, detail) =>
            {
                win.Dispatcher.Invoke(() =>
                {
                    txtPercent.Text = pct + "%";
                    txtProgressTitle.Text = title;
                    txtProgressDetail.Text = detail;
                    double maxW = ((FrameworkElement)progressFill.Parent).ActualWidth;
                    if (maxW <= 0) maxW = 416;
                    progressFill.Width = Math.Max(0, maxW * pct / 100.0);
                });
            };

            btnInstall.Click += async (s, e) =>
            {
                string targetDir = (txtInstallDir.Text ?? "").Trim();
                if (string.IsNullOrEmpty(targetDir))
                {
                    MessageBox.Show("请选择有效的安装目录。", SystemIntegration.AppName, MessageBoxButton.OK, MessageBoxImage.Warning);
                    return;
                }
                installedFinalDir = targetDir;
                bool desktop = chkDesktop.IsChecked == true;
                bool dev = chkDevShortcut.IsChecked == true;
                bool autoStart = chkAutoStart.IsChecked == true;

                busy = true;
                btnClose.IsEnabled = false;
                heroTitle.Text = "正在安装 宿伴";
                heroSub.Text = "奶蛙正在整理行李，很快就好…";
                showView(viewProgress);
                updateProgress(2, CoreInstaller.FriendlyTips[0], "正在校验安装包…");

                try
                {
                    await Task.Run(() => CoreInstaller.RunInstall(selfExe, targetDir, desktop, dev, autoStart, true, updateProgress));
                    busy = false;
                    btnClose.IsEnabled = true;
                    heroTitle.Text = "安装完成，奶蛙已就位！";
                    heroSub.Text = "点右下角「修炼手册」即可轻松上手";
                    txtInstalledPath.Text = targetDir;
                    showView(viewComplete);
                }
                catch (Exception ex)
                {
                    busy = false;
                    btnClose.IsEnabled = true;
                    MessageBox.Show("安装过程中出现错误：\n" + ex.Message, "安装失败", MessageBoxButton.OK, MessageBoxImage.Error);
                    heroTitle.Text = "宿伴 Soulband";
                    heroSub.Text = "寝室里的温柔 AI 伴侣与桌面宠物";
                    showView(viewWelcome);
                }
            };

            chkLaunchNow.Checked += (s, e) => btnFinish.Content = "完成并启动";
            chkLaunchNow.Unchecked += (s, e) => btnFinish.Content = "完成";

            btnFinish.Click += (s, e) =>
            {
                if (!uninstall && chkLaunchNow.IsChecked == true)
                {
                    string mainExe = Path.Combine(installedFinalDir, "Soulband.exe");
                    if (File.Exists(mainExe))
                    {
                        try
                        {
                            Process.Start(new ProcessStartInfo
                            {
                                FileName = mainExe,
                                WorkingDirectory = installedFinalDir,
                                UseShellExecute = true
                            });
                        }
                        catch { }
                    }
                }
                win.Close();
            };

            string uninstallTargetDir = !string.IsNullOrWhiteSpace(customDir) ? customDir : Path.GetDirectoryName(selfExe);
            if (uninstall)
            {
                win.Title = "卸载 宿伴 Soulband";
                heroTitle.Text = "卸载 宿伴 Soulband";
                heroSub.Text = "奶蛙会想你的，随时欢迎回来";
                txtUninstallDir.Text = "移除位置：" + uninstallTargetDir;
                showView(viewUninstall);
            }

            btnCancelUninstall.Click += (s, e) => win.Close();
            btnConfirmUninstall.Click += async (s, e) =>
            {
                bool delData = chkDeleteData.IsChecked == true;
                busy = true;
                btnClose.IsEnabled = false;
                heroTitle.Text = "正在卸载…";
                heroSub.Text = "请稍候片刻";
                showView(viewProgress);
                updateProgress(10, "正在卸载宿伴…", "正在移除程序组件…");

                try
                {
                    await Task.Run(() => CoreInstaller.RunUninstall(uninstallTargetDir, delData, (p, d) => updateProgress(p, "正在卸载宿伴…", d)));
                    busy = false;
                    btnClose.IsEnabled = true;
                    heroTitle.Text = "已成功卸载";
                    heroSub.Text = delData ? "程序与本地存档均已清理" : "程序已移除，本地存档已为您保留";
                    chkLaunchNow.Visibility = Visibility.Collapsed;
                    btnFinish.Content = "完成";
                    txtInstalledPath.Text = "";
                    showView(viewComplete);
                }
                catch (Exception ex)
                {
                    busy = false;
                    btnClose.IsEnabled = true;
                    MessageBox.Show("卸载失败：\n" + ex.Message, "卸载错误", MessageBoxButton.OK, MessageBoxImage.Error);
                    showView(viewUninstall);
                }
            };

            if (!string.IsNullOrEmpty(previewPage))
            {
                if (previewPage == "expanded")
                {
                    optionsCard.Visibility = Visibility.Visible;
                    btnToggleOptions.Content = "收起选项 ▴";
                }
                else if (previewPage == "progress")
                {
                    heroTitle.Text = "正在安装 宿伴";
                    heroSub.Text = "奶蛙正在整理行李，很快就好…";
                    showView(viewProgress);
                    win.Loaded += (s, e) => updateProgress(68, "正在为奶蛙布置桌面小屋…", "正在释放文件 1840 / 2710");
                }
                else if (previewPage == "done")
                {
                    heroTitle.Text = "安装完成，奶蛙已就位！";
                    heroSub.Text = "点右下角「修炼手册」即可轻松上手";
                    txtInstalledPath.Text = defaultDir;
                    showView(viewComplete);
                }
                else if (previewPage == "uninstall")
                {
                    heroTitle.Text = "卸载 宿伴 Soulband";
                    heroSub.Text = "奶蛙会想你的，随时欢迎回来";
                    txtUninstallDir.Text = "移除位置：" + defaultDir;
                    showView(viewUninstall);
                }

                if (!string.IsNullOrEmpty(screenshotOut))
                {
                    win.ShowActivated = false;
                    win.Left = -2000;
                    win.Top = -2000;
                    win.ContentRendered += (s, e) =>
                    {
                        var timer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(220) };
                        timer.Tick += (ts, te) =>
                        {
                            timer.Stop();
                            try
                            {
                                var dpi = VisualTreeHelper.GetDpi(win);
                                int pw = (int)Math.Ceiling(win.ActualWidth * dpi.DpiScaleX);
                                int ph = (int)Math.Ceiling(win.ActualHeight * dpi.DpiScaleY);
                                var rtb = new RenderTargetBitmap(pw, ph, dpi.PixelsPerInchX, dpi.PixelsPerInchY, PixelFormats.Pbgra32);
                                rtb.Render(win);
                                var enc = new PngBitmapEncoder();
                                enc.Frames.Add(BitmapFrame.Create(rtb));
                                Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(screenshotOut)));
                                using (var outFs = File.Create(screenshotOut)) enc.Save(outFs);
                            }
                            finally
                            {
                                win.Close();
                            }
                        };
                        timer.Start();
                    };
                }
            }

            app.Run(win);
            return 0;
        }
    }
}
