using System;
using System.Collections.Generic;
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
            "正在配置本地与云端双存档引擎…",
            "正在生成快捷方式与系统入口…"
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
                    // Strip optional leading "Soulband\" folder if present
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
                        if (progress != null) progress(pct, tip, "正在释放文件 (" + done + " / " + totalEntries + ")");
                    }
                }
            }

            // Write .installed marker so Soulband.exe routes user data into %LOCALAPPDATA%\Soulband\data
            File.WriteAllText(Path.Combine(installDir, ".installed"), "installed\r\n", Encoding.ASCII);

            // Copy pure UI stub (first payloadOffset bytes) as Uninstall.exe (lightweight ~220KB uninstaller!)
            if (progress != null) progress(95, FriendlyTips[4], "正在生成同款卸载程序…");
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

            // Shortcuts & Windows Apps registration
            if (progress != null) progress(98, FriendlyTips[4], "正在创建快捷方式与注册信息…");
            string mainExe = Path.Combine(installDir, "Soulband.exe");
            string iconLoc = mainExe + ",0";

            if (createStartMenu)
            {
                string startDir = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.Programs),
                    SystemIntegration.AppName
                );
                SystemIntegration.CreateShortcut(
                    Path.Combine(startDir, SystemIntegration.AppName + ".lnk"),
                    mainExe, "", installDir, iconLoc, "启动 宿伴 Soulband（用户版）"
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
            if (progress != null) progress(100, "安装完成，奶蛙已就位！", "全部组件安装完成");
        }

        public static void RunUninstall(string installDir, bool removeUserData, Action<int, string> progress)
        {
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

            if (progress != null) progress(70, "正在删除程序文件…");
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

            // Schedule self-cleanup of Uninstall.exe & empty installDir after process exits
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
        Title='宿伴 Soulband 安装向导'
        Width='704' Height='560'
        WindowStartupLocation='CenterScreen'
        WindowStyle='None'
        AllowsTransparency='True'
        Background='Transparent'
        ResizeMode='NoResize'
        FontFamily='Microsoft YaHei UI, Segoe UI'>
  <Window.Resources>
    <Style x:Key='MilkCheckBox' TargetType='CheckBox'>
      <Setter Property='Foreground' Value='#243D36'/>
      <Setter Property='FontSize' Value='13.5'/>
      <Setter Property='Cursor' Value='Hand'/>
      <Setter Property='VerticalContentAlignment' Value='Center'/>
      <Setter Property='Template'>
        <Setter.Value>
          <ControlTemplate TargetType='CheckBox'>
            <StackPanel Orientation='Horizontal' VerticalAlignment='Center'>
              <Border x:Name='Box' Width='20' Height='20' CornerRadius='6'
                      Background='#FCFBF3' BorderBrush='#C6D6CB' BorderThickness='1.5'
                      Margin='0,0,10,0' VerticalAlignment='Center'>
                <Path x:Name='CheckMark' Data='M4,10 L8,14 L15,5'
                      Stroke='White' StrokeThickness='2.2' StrokeStartLineCap='Round'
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
      <Setter Property='Foreground' Value='#FFFDF6'/>
      <Setter Property='FontSize' Value='14.5'/>
      <Setter Property='FontWeight' Value='SemiBold'/>
      <Setter Property='Padding' Value='26,11'/>
      <Setter Property='Cursor' Value='Hand'/>
      <Setter Property='BorderThickness' Value='0'/>
      <Setter Property='Template'>
        <Setter.Value>
          <ControlTemplate TargetType='Button'>
            <Border x:Name='Bd' Background='{TemplateBinding Background}' CornerRadius='14'
                    Padding='{TemplateBinding Padding}'>
              <ContentPresenter HorizontalAlignment='Center' VerticalAlignment='Center'/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property='IsMouseOver' Value='True'>
                <Setter TargetName='Bd' Property='Background' Value='#164638'/>
              </Trigger>
              <Trigger Property='IsPressed' Value='True'>
                <Setter TargetName='Bd' Property='Background' Value='#11372C'/>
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
            <Border x:Name='Bd' Background='{TemplateBinding Background}' CornerRadius='14'
                    Padding='{TemplateBinding Padding}'>
              <ContentPresenter HorizontalAlignment='Center' VerticalAlignment='Center'/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property='IsMouseOver' Value='True'>
                <Setter TargetName='Bd' Property='Background' Value='#FFD048'/>
              </Trigger>
              <Trigger Property='IsPressed' Value='True'>
                <Setter TargetName='Bd' Property='Background' Value='#F4BE2B'/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>

    <Style x:Key='SecondaryButton' TargetType='Button'>
      <Setter Property='Background' Value='#EBF4EE'/>
      <Setter Property='Foreground' Value='#1E5345'/>
      <Setter Property='FontSize' Value='13'/>
      <Setter Property='FontWeight' Value='SemiBold'/>
      <Setter Property='Padding' Value='16,9'/>
      <Setter Property='Cursor' Value='Hand'/>
      <Setter Property='BorderThickness' Value='0'/>
      <Setter Property='Template'>
        <Setter.Value>
          <ControlTemplate TargetType='Button'>
            <Border x:Name='Bd' Background='{TemplateBinding Background}' CornerRadius='12'
                    Padding='{TemplateBinding Padding}'>
              <ContentPresenter HorizontalAlignment='Center' VerticalAlignment='Center'/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property='IsMouseOver' Value='True'>
                <Setter TargetName='Bd' Property='Background' Value='#DCEDE2'/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>

    <Style x:Key='DangerButton' TargetType='Button' BasedOn='{StaticResource PrimaryButton}'>
      <Setter Property='Background' Value='#C44D36'/>
      <Setter Property='Foreground' Value='White'/>
      <Setter Property='Template'>
        <Setter.Value>
          <ControlTemplate TargetType='Button'>
            <Border x:Name='Bd' Background='{TemplateBinding Background}' CornerRadius='14'
                    Padding='{TemplateBinding Padding}'>
              <ContentPresenter HorizontalAlignment='Center' VerticalAlignment='Center'/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property='IsMouseOver' Value='True'>
                <Setter TargetName='Bd' Property='Background' Value='#A63B27'/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>

    <Style x:Key='WinIconBtn' TargetType='Button'>
      <Setter Property='Width' Value='30'/>
      <Setter Property='Height' Value='30'/>
      <Setter Property='Foreground' Value='#E8F5ED'/>
      <Setter Property='Background' Value='#22FFFFFF'/>
      <Setter Property='FontSize' Value='13'/>
      <Setter Property='Cursor' Value='Hand'/>
      <Setter Property='BorderThickness' Value='0'/>
      <Setter Property='Template'>
        <Setter.Value>
          <ControlTemplate TargetType='Button'>
            <Border x:Name='Bd' Background='{TemplateBinding Background}' CornerRadius='15'>
              <ContentPresenter HorizontalAlignment='Center' VerticalAlignment='Center'/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property='IsMouseOver' Value='True'>
                <Setter TargetName='Bd' Property='Background' Value='#44FFFFFF'/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>
  </Window.Resources>

  <Border Margin='14' CornerRadius='26' Background='#F8F7EF' BorderBrush='#E0E3D7' BorderThickness='1'>
    <Border.Effect>
      <DropShadowEffect BlurRadius='24' ShadowDepth='6' Direction='270' Opacity='0.22' Color='#163329'/>
    </Border.Effect>
    <Grid>
      <Grid.RowDefinitions>
        <RowDefinition Height='178'/>
        <RowDefinition Height='*'/>
      </Grid.RowDefinitions>

      <!-- Hero Banner matching Soulband Home Banner -->
      <Border x:Name='DragHeader' Grid.Row='0' CornerRadius='25,25,0,0' ClipToBounds='True'>
        <Border.Background>
          <LinearGradientBrush StartPoint='0,0' EndPoint='1,1'>
            <GradientStop Color='#1B4C3E' Offset='0'/>
            <GradientStop Color='#24614F' Offset='0.62'/>
            <GradientStop Color='#34765E' Offset='1'/>
          </LinearGradientBrush>
        </Border.Background>
        <Grid>
          <!-- Soft hills & sunlit halo -->
          <Canvas IsHitTestVisible='False'>
            <Ellipse Width='210' Height='210' Canvas.Left='410' Canvas.Top='8' Fill='#457F64' Opacity='0.78'/>
            <Ellipse Width='166' Height='166' Canvas.Left='432' Canvas.Top='30' Fill='#669B78' Opacity='0.72'/>
            <Path Fill='#36715A' Data='M0,178 Q150,104 330,142 T680,98 L680,178 Z'/>
            <Path Fill='#5E9174' Data='M170,178 Q290,130 430,154 T680,134 L680,178 Z'/>
            <!-- Golden 4-point sparkles -->
            <Path Fill='#FFE590' Data='M416,42 Q416,50 424,50 Q416,50 416,58 Q416,50 408,50 Q416,50 416,42 Z'/>
            <Path Fill='#FFE590' Data='M594,58 Q594,64 600,64 Q594,64 594,70 Q594,64 588,64 Q594,64 594,58 Z'/>
            <Ellipse Width='5' Height='5' Canvas.Left='398' Canvas.Top='96' Fill='#FFE590'/>
            <Ellipse Width='6' Height='6' Canvas.Left='612' Canvas.Top='102' Fill='#FFE590' Opacity='0.85'/>
          </Canvas>

          <!-- Frog hero art -->
          <Image x:Name='HeroFrog' Width='164' Height='164' HorizontalAlignment='Right' VerticalAlignment='Bottom'
                 Margin='0,0,66,-8' Stretch='Uniform' RenderOptions.BitmapScalingMode='HighQuality'/>

          <!-- Window control buttons -->
          <StackPanel Orientation='Horizontal' HorizontalAlignment='Right' VerticalAlignment='Top' Margin='0,14,16,0'>
            <Button x:Name='BtnMin' Content='—' Style='{StaticResource WinIconBtn}' Margin='0,0,8,0' ToolTip='最小化'/>
            <Button x:Name='BtnClose' Content='✕' Style='{StaticResource WinIconBtn}' ToolTip='关闭'/>
          </StackPanel>

          <!-- Brand copy -->
          <StackPanel Margin='34,22,220,20' VerticalAlignment='Center'>
            <StackPanel Orientation='Horizontal' VerticalAlignment='Center' Margin='0,0,0,10'>
              <Border Background='#28FFFFFF' CornerRadius='10' Padding='9,3' Margin='0,0,8,0'>
                <TextBlock Text='宿伴 SOULBAND' Foreground='#FFF5D6' FontSize='11.5' FontWeight='Bold'/>
              </Border>
              <Border Background='#FFDE78' CornerRadius='10' Padding='8,3'>
                <TextBlock Text='v0.8.2' Foreground='#164638' FontSize='11.5' FontWeight='Bold'/>
              </Border>
            </StackPanel>
            <TextBlock x:Name='HeroTitle' Text='欢迎安装 宿伴 Soulband'
                       Foreground='#FFFFFF' FontSize='25' FontWeight='Bold'/>
            <TextBlock x:Name='HeroSub' Text='寝室的第五位伙伴 · 桌面宠物、公约定时广播与多端互通'
                       Foreground='#E4F3EA' FontSize='13.5' Margin='0,8,0,0' TextWrapping='Wrap'/>
          </StackPanel>
        </Grid>
      </Border>

      <!-- Main Body Area -->
      <Grid Grid.Row='1' Margin='28,22,28,22'>
        <!-- VIEW 1: Welcome & Options -->
        <Grid x:Name='ViewWelcome' Visibility='Visible'>
          <Grid.RowDefinitions>
            <RowDefinition Height='Auto'/>
            <RowDefinition Height='Auto'/>
            <RowDefinition Height='*'/>
            <RowDefinition Height='Auto'/>
          </Grid.RowDefinitions>

          <!-- Card 1: Install Directory -->
          <Border Grid.Row='0' Background='White' CornerRadius='20' BorderBrush='#EBEDE4' BorderThickness='1' Padding='20,16'>
            <StackPanel>
              <DockPanel Margin='0,0,0,10'>
                <TextBlock Text='安装位置' FontSize='15' FontWeight='SemiBold' Foreground='#1D3D35'/>
                <TextBlock x:Name='TxtDiskSpace' DockPanel.Dock='Right' HorizontalAlignment='Right'
                           Text='约需 850 MB 空间' FontSize='12.5' Foreground='#627368' VerticalAlignment='Center'/>
              </DockPanel>
              <Grid>
                <Grid.ColumnDefinitions>
                  <ColumnDefinition Width='*'/>
                  <ColumnDefinition Width='10'/>
                  <ColumnDefinition Width='Auto'/>
                </Grid.ColumnDefinitions>
                <Border Grid.Column='0' Background='#FCFBF3' BorderBrush='#DFDFCE' BorderThickness='1' CornerRadius='12' Padding='12,8'>
                  <TextBox x:Name='TxtInstallDir' Background='Transparent' BorderThickness='0'
                           Foreground='#243D36' FontSize='13.5' VerticalAlignment='Center'/>
                </Border>
                <Button x:Name='BtnBrowse' Grid.Column='2' Content='更改目录' Style='{StaticResource SecondaryButton}'/>
              </Grid>
            </StackPanel>
          </Border>

          <!-- Card 2: Shortcuts & Tasks -->
          <Border Grid.Row='1' Background='White' CornerRadius='20' BorderBrush='#EBEDE4' BorderThickness='1' Padding='20,16' Margin='0,14,0,0'>
            <StackPanel>
              <TextBlock Text='快捷方式与启动项' FontSize='15' FontWeight='SemiBold' Foreground='#1D3D35' Margin='0,0,0,12'/>
              <CheckBox x:Name='ChkDesktop' Content='创建桌面快捷方式（推荐）' IsChecked='True' Style='{StaticResource MilkCheckBox}' Margin='0,0,0,10'/>
              <CheckBox x:Name='ChkDevShortcut' Content='同时创建「开发者版」快捷方式（含体验演示面板）' IsChecked='False' Style='{StaticResource MilkCheckBox}' Margin='0,0,0,10'/>
              <CheckBox x:Name='ChkAutoStart' Content='开机自动启动 宿伴 Soulband' IsChecked='False' Style='{StaticResource MilkCheckBox}'/>
            </StackPanel>
          </Border>

          <!-- Footer Actions -->
          <DockPanel Grid.Row='3' VerticalAlignment='Bottom'>
            <TextBlock Text='用户存档保存于 %LOCALAPPDATA%\Soulband，覆盖升级不丢数据'
                       FontSize='12' Foreground='#6D7E74' VerticalAlignment='Center'/>
            <StackPanel DockPanel.Dock='Right' Orientation='Horizontal' HorizontalAlignment='Right'>
              <Button x:Name='BtnInstall' Content='立即安装' Style='{StaticResource PrimaryButton}' MinWidth='136'/>
            </StackPanel>
          </DockPanel>
        </Grid>

        <!-- VIEW 2: Progress -->
        <Grid x:Name='ViewProgress' Visibility='Collapsed'>
          <Border Background='White' CornerRadius='22' BorderBrush='#EBEDE4' BorderThickness='1' Padding='28,28' VerticalAlignment='Center'>
            <StackPanel>
              <DockPanel Margin='0,0,0,14'>
                <TextBlock x:Name='TxtProgressTitle' Text='正在为奶蛙布置桌面小屋…'
                           FontSize='18' FontWeight='Bold' Foreground='#1A473A' VerticalAlignment='Center'/>
                <TextBlock x:Name='TxtPercent' DockPanel.Dock='Right' HorizontalAlignment='Right'
                           Text='0%' FontSize='22' FontWeight='Bold' Foreground='#21594C'/>
              </DockPanel>
              <!-- Custom rounded progress track -->
              <Border Height='14' CornerRadius='7' Background='#EFEEE6' ClipToBounds='True'>
                <Border x:Name='ProgressFill' HorizontalAlignment='Left' Width='0' CornerRadius='7'>
                  <Border.Background>
                    <LinearGradientBrush StartPoint='0,0' EndPoint='1,0'>
                      <GradientStop Color='#7AC19E' Offset='0'/>
                      <GradientStop Color='#21594C' Offset='1'/>
                    </LinearGradientBrush>
                  </Border.Background>
                </Border>
              </Border>
              <TextBlock x:Name='TxtProgressDetail' Text='正在准备安装文件…'
                         FontSize='13' Foreground='#627368' Margin='0,14,0,0'/>
              <TextBlock Text='无需额外下载 Python 或运行库，安装很快完成'
                         FontSize='12' Foreground='#8A9990' Margin='0,6,0,0'/>
            </StackPanel>
          </Border>
        </Grid>

        <!-- VIEW 3: Complete -->
        <Grid x:Name='ViewComplete' Visibility='Collapsed'>
          <Grid.RowDefinitions>
            <RowDefinition Height='*'/>
            <RowDefinition Height='Auto'/>
          </Grid.RowDefinitions>
          <Border Grid.Row='0' Background='White' CornerRadius='22' BorderBrush='#EBEDE4' BorderThickness='1' Padding='28,26' VerticalAlignment='Center'>
            <StackPanel>
              <StackPanel Orientation='Horizontal' Margin='0,0,0,12'>
                <Border Width='36' Height='36' CornerRadius='18' Background='#E3F3E9' Margin='0,0,12,0'>
                  <Path Data='M10,18 L15.5,23.5 L26,12.5' Stroke='#21594C' StrokeThickness='3'
                        StrokeStartLineCap='Round' StrokeEndLineCap='Round' StrokeLineJoin='Round'/>
                </Border>
                <TextBlock x:Name='TxtDoneTitle' Text='安装完成，奶蛙已就位！' FontSize='20' FontWeight='Bold'
                           Foreground='#184538' VerticalAlignment='Center'/>
              </StackPanel>
              <TextBlock x:Name='TxtDoneDesc'
                         Text='宿伴 Soulband 已安装至您的电脑。首次打开后，可跟着奶蛙的「修炼手册」快速体验公约、待办与多端联机。'
                         FontSize='13.5' Foreground='#4A6156' TextWrapping='Wrap' LineHeight='22' Margin='0,0,0,16'/>
              <CheckBox x:Name='ChkLaunchNow' Content='立即启动 宿伴 Soulband' IsChecked='True' Style='{StaticResource MilkCheckBox}'/>
            </StackPanel>
          </Border>
          <DockPanel Grid.Row='1' Margin='0,14,0,0'>
            <TextBlock x:Name='TxtInstalledPath' FontSize='12' Foreground='#6D7E74' VerticalAlignment='Center' TextTrimming='CharacterEllipsis' MaxWidth='420'/>
            <Button x:Name='BtnFinish' DockPanel.Dock='Right' HorizontalAlignment='Right'
                    Content='完成并启动' Style='{StaticResource WarmButton}' MinWidth='148'/>
          </DockPanel>
        </Grid>

        <!-- VIEW 4: Uninstall -->
        <Grid x:Name='ViewUninstall' Visibility='Collapsed'>
          <Grid.RowDefinitions>
            <RowDefinition Height='*'/>
            <RowDefinition Height='Auto'/>
          </Grid.RowDefinitions>
          <Border Grid.Row='0' Background='White' CornerRadius='22' BorderBrush='#EBEDE4' BorderThickness='1' Padding='26,24' VerticalAlignment='Center'>
            <StackPanel>
              <TextBlock Text='确定要卸载 宿伴 Soulband 吗？' FontSize='19' FontWeight='Bold' Foreground='#184538' Margin='0,0,0,10'/>
              <TextBlock x:Name='TxtUninstallDir' Text='安装目录：' FontSize='13' Foreground='#566B60' TextWrapping='Wrap' Margin='0,0,0,16'/>
              <CheckBox x:Name='ChkDeleteData' Content='同时删除本机保存的寝室数据与宠物存档（默认保留）'
                        IsChecked='False' Style='{StaticResource MilkCheckBox}'/>
              <TextBlock Text='保留存档后，下次重新安装宿伴仍可找回您的奶家伙伴与寝室记录。'
                         FontSize='12' Foreground='#7A8B81' Margin='30,6,0,0'/>
            </StackPanel>
          </Border>
          <DockPanel Grid.Row='1' Margin='0,14,0,0'>
            <StackPanel DockPanel.Dock='Right' Orientation='Horizontal' HorizontalAlignment='Right'>
              <Button x:Name='BtnCancelUninstall' Content='取消' Style='{StaticResource SecondaryButton}' MinWidth='96' Margin='0,0,10,0'/>
              <Button x:Name='BtnConfirmUninstall' Content='确认卸载' Style='{StaticResource DangerButton}' MinWidth='126'/>
            </StackPanel>
          </DockPanel>
        </Grid>
      </Grid>
    </Grid>
  </Border>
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
                    return string.Format("约需 850 MB · 当前盘剩余 {0:0.1} GB", gb);
                }
            }
            catch { }
            return "约需 850 MB 空间";
        }

        [STAThread]
        public static int Main(string[] args)
        {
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

            // Silent CLI mode (for automated verification & unattended deployment)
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

            // Interactive Soulband-themed WPF Wizard
            var app = new Application();
            var win = (Window)XamlReader.Parse(WindowXaml);

            var heroFrog = (Image)win.FindName("HeroFrog");
            var dragHeader = (Border)win.FindName("DragHeader");
            var heroTitle = (TextBlock)win.FindName("HeroTitle");
            var heroSub = (TextBlock)win.FindName("HeroSub");
            var btnMin = (Button)win.FindName("BtnMin");
            var btnClose = (Button)win.FindName("BtnClose");

            var viewWelcome = (Grid)win.FindName("ViewWelcome");
            var viewProgress = (Grid)win.FindName("ViewProgress");
            var viewComplete = (Grid)win.FindName("ViewComplete");
            var viewUninstall = (Grid)win.FindName("ViewUninstall");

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

            var txtDoneTitle = (TextBlock)win.FindName("TxtDoneTitle");
            var txtDoneDesc = (TextBlock)win.FindName("TxtDoneDesc");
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

            bool busy = false;
            string installedFinalDir = defaultDir;

            dragHeader.MouseLeftButtonDown += (s, e) =>
            {
                if (e.ButtonState == MouseButtonState.Pressed) win.DragMove();
            };
            btnMin.Click += (s, e) => win.WindowState = WindowState.Minimized;
            btnClose.Click += (s, e) =>
            {
                if (busy) return;
                win.Close();
            };

            txtInstallDir.TextChanged += (s, e) => txtDiskSpace.Text = FormatDiskSpace(txtInstallDir.Text);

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

            Action<Grid> showView = target =>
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
                    if (maxW <= 0) maxW = 560;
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
                heroTitle.Text = "正在安装 宿伴 Soulband";
                heroSub.Text = "请稍候片刻，奶蛙正在整理行李住进你的电脑…";
                showView(viewProgress);
                updateProgress(2, CoreInstaller.FriendlyTips[0], "正在校验安装包…");

                try
                {
                    await Task.Run(() => CoreInstaller.RunInstall(selfExe, targetDir, desktop, dev, autoStart, true, updateProgress));
                    busy = false;
                    btnClose.IsEnabled = true;
                    heroTitle.Text = "欢迎来到奶家寝室！";
                    heroSub.Text = "宿伴 Soulband 已准备就绪，随时陪伴你的寝室日常";
                    txtInstalledPath.Text = "安装目录：" + targetDir;
                    showView(viewComplete);
                }
                catch (Exception ex)
                {
                    busy = false;
                    btnClose.IsEnabled = true;
                    MessageBox.Show("安装过程中出现错误：\n" + ex.Message, "安装失败", MessageBoxButton.OK, MessageBoxImage.Error);
                    heroTitle.Text = "欢迎安装 宿伴 Soulband";
                    heroSub.Text = "寝室的第五位伙伴 · 桌面宠物、公约定时广播与多端互通";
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

            // Uninstall mode setup
            string uninstallTargetDir = !string.IsNullOrWhiteSpace(customDir) ? customDir : Path.GetDirectoryName(selfExe);
            if (uninstall)
            {
                win.Title = "卸载 宿伴 Soulband";
                heroTitle.Text = "卸载 宿伴 Soulband";
                heroSub.Text = "奶蛙会想你的，随时欢迎再次相伴";
                txtUninstallDir.Text = "将从此位置移除程序文件：" + uninstallTargetDir;
                showView(viewUninstall);
            }

            btnCancelUninstall.Click += (s, e) => win.Close();
            btnConfirmUninstall.Click += async (s, e) =>
            {
                bool delData = chkDeleteData.IsChecked == true;
                busy = true;
                btnClose.IsEnabled = false;
                heroTitle.Text = "正在卸载 宿伴 Soulband";
                showView(viewProgress);
                updateProgress(10, "正在卸载宿伴…", "正在移除程序组件…");

                try
                {
                    await Task.Run(() => CoreInstaller.RunUninstall(uninstallTargetDir, delData, (p, d) => updateProgress(p, "正在卸载宿伴…", d)));
                    busy = false;
                    btnClose.IsEnabled = true;
                    heroTitle.Text = "卸载已完成";
                    heroSub.Text = delData ? "程序与本地存档均已清理干净" : "程序已移除，本地存档已为您安全保留";
                    txtDoneTitle.Text = "已成功卸载 宿伴 Soulband";
                    txtDoneDesc.Text = delData
                        ? "宿伴程序及本机存档均已从您的电脑中移除。"
                        : "宿伴程序已移除；您的寝室与宠物存档仍保留在 %LOCALAPPDATA%\\Soulband 中。";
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

            // Preview / screenshot verification mode (renders target page to PNG and exits cleanly)
            if (!string.IsNullOrEmpty(previewPage))
            {
                if (previewPage == "progress")
                {
                    heroTitle.Text = "正在安装 宿伴 Soulband";
                    heroSub.Text = "请稍候片刻，奶蛙正在整理行李住进你的电脑…";
                    showView(viewProgress);
                    win.Loaded += (s, e) => updateProgress(68, "正在为奶蛙布置桌面小屋…", "正在释放文件 (1840 / 2710)");
                }
                else if (previewPage == "done")
                {
                    heroTitle.Text = "欢迎来到奶家寝室！";
                    heroSub.Text = "宿伴 Soulband 已准备就绪，随时陪伴你的寝室日常";
                    txtInstalledPath.Text = "安装目录：" + defaultDir;
                    showView(viewComplete);
                }
                else if (previewPage == "uninstall")
                {
                    heroTitle.Text = "卸载 宿伴 Soulband";
                    heroSub.Text = "奶蛙会想你的，随时欢迎再次相伴";
                    txtUninstallDir.Text = "将从此位置移除程序文件：" + defaultDir;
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
                                var rtb = new RenderTargetBitmap((int)win.ActualWidth, (int)win.ActualHeight, 96, 96, PixelFormats.Pbgra32);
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
