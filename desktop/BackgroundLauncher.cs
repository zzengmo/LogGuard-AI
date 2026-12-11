using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyTitle("LogGuard AI Background")]
[assembly: AssemblyProduct("LogGuard AI")]
[assembly: AssemblyFileVersion("1.0.0.0")]

internal static class BackgroundLauncher
{
    [STAThread]
    private static int Main(string[] args)
    {
        int port = 8766;
        try
        {
            if (args.Length != 0 && (args.Length != 2 || args[0] != "--port" ||
                !Int32.TryParse(args[1], out port) || port < 1 || port > 65535))
                throw new ArgumentException("포트 번호를 확인하세요.");

            string root = AppDomain.CurrentDomain.BaseDirectory;
            string key;
            using (var sha = SHA256.Create())
                key = BitConverter.ToString(sha.ComputeHash(
                    Encoding.UTF8.GetBytes(root.ToUpperInvariant() + "|" + port)), 0, 12).Replace("-", "");

            using (var mutex = new Mutex(false, @"Local\LogGuardAI-Background-" + key))
            {
                bool owns;
                try { owns = mutex.WaitOne(0); }
                catch (AbandonedMutexException) { owns = true; }
                if (!owns) return 0;
                try { StartMonitor(root, port); }
                finally { mutex.ReleaseMutex(); }
            }
            return 0;
        }
        catch (Exception error)
        {
            MessageBox.Show(error.Message, "LogGuard AI", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }

    private static void StartMonitor(string root, int port)
    {
        string launcher = Path.Combine(root, "run_monitor.ps1");
        if (!File.Exists(launcher))
            throw new FileNotFoundException("LogGuard AI 프로젝트 폴더 안에서 실행하세요.");
        string powershell = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.System),
            "WindowsPowerShell", "v1.0", "powershell.exe");
        var options = new ProcessStartInfo(powershell,
            "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File \"" + launcher + "\" -Background -Port " + port)
        {
            WorkingDirectory = root,
            UseShellExecute = false,
            CreateNoWindow = true
        };
        using (var process = Process.Start(options))
        {
            if (!process.WaitForExit(50000))
                throw new InvalidOperationException("감시 서비스 시작이 지연되고 있습니다. 트레이 상태를 확인하세요.");
            if (process.ExitCode != 0)
                throw new InvalidOperationException("감시 서비스를 시작하지 못했습니다. LogGuard AI.exe에서 연결 상태를 확인하세요.");
        }
    }
}

