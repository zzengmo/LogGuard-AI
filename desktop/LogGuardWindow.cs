using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net.Http;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

[assembly: AssemblyTitle("LogGuard AI")]
[assembly: AssemblyProduct("LogGuard AI")]
[assembly: AssemblyFileVersion("1.0.0.0")]

internal static class Program
{
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern IntPtr LoadLibrary(string path);

    [STAThread]
    private static void Main(string[] args)
    {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        int port = 8766;
        if (args.Length != 0 && (args.Length != 2 || args[0] != "--port" ||
            !Int32.TryParse(args[1], out port) || port < 1 || port > 65535))
        {
            MessageBox.Show("포트 번호를 확인하세요.", "LogGuard AI");
            return;
        }

        string root = AppDomain.CurrentDomain.BaseDirectory;
        string desktop = Path.Combine(root, "desktop");
        AppDomain.CurrentDomain.AssemblyResolve += delegate(object sender, ResolveEventArgs request)
        {
            string name = new AssemblyName(request.Name).Name;
            if (name != "Microsoft.Web.WebView2.Core" && name != "Microsoft.Web.WebView2.WinForms")
                return null;
            return Assembly.LoadFrom(Path.Combine(desktop, name + ".dll"));
        };
        try
        {
            if (LoadLibrary(Path.Combine(desktop, "WebView2Loader.dll")) == IntPtr.Zero)
                throw new InvalidOperationException("desktop 폴더의 WebView2 실행 파일을 찾을 수 없습니다.");
            Run(root, port);
        }
        catch (Exception error)
        {
            MessageBox.Show(error.Message, "LogGuard AI", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }

    private static void Run(string root, int port)
    {
        string profile;
        using (SHA256 sha = SHA256.Create())
            profile = BitConverter.ToString(sha.ComputeHash(Encoding.UTF8.GetBytes(root.ToUpperInvariant() + "|" + port)), 0, 12).Replace("-", "");
        string name = @"Local\LogGuardAI-" + profile;
        using (var wake = new EventWaitHandle(false, EventResetMode.AutoReset, name + "-Open"))
        using (var mutex = new Mutex(false, name))
        {
            bool ownsWindow;
            try { ownsWindow = mutex.WaitOne(0); }
            catch (AbandonedMutexException) { ownsWindow = true; }

            if (!ownsWindow)
            {
                wake.Set();
                return;
            }

            try
            {
                using (var window = new MonitorWindow(root, port, profile, wake))
                    Application.Run(window);
            }
            finally { mutex.ReleaseMutex(); }
        }
    }
}

internal sealed class MonitorWindow : Form
{
    private readonly string root;
    private readonly Uri home;
    private readonly string profile;
    private readonly HttpClient client = new HttpClient(new HttpClientHandler { UseProxy = false, AllowAutoRedirect = false });
    private readonly CancellationTokenSource lifetime = new CancellationTokenSource();
    private readonly RegisteredWaitHandle activation;
    private readonly Panel statusPanel;
    private readonly Panel dashboardHost;
    private readonly Label detail;
    private readonly Button retry;
    private WebView2 view;
    private Button maximizeButton;

    public MonitorWindow(string root, int port, string profile, EventWaitHandle wake)
    {
        this.root = root;
        this.profile = profile;
        home = new Uri("http://127.0.0.1:" + port + "/");
        client.Timeout = TimeSpan.FromSeconds(1);
        Text = "LogGuard AI";
        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        StartPosition = FormStartPosition.CenterScreen;
        MinimumSize = new Size(760, 620);
        var screen = Screen.FromPoint(Cursor.Position).WorkingArea;
        Size = new Size(Math.Min(1370, screen.Width), Math.Min(900, screen.Height));
        AutoScaleMode = AutoScaleMode.Dpi;
        BackColor = Color.FromArgb(17, 15, 17);

        statusPanel = new Panel { Dock = DockStyle.Fill, BackColor = BackColor };
        var body = new TableLayoutPanel { Anchor = AnchorStyles.None, AutoSize = true, ColumnCount = 1 };
        body.Controls.Add(new Label {
            Text = "LogGuard AI", AutoSize = true, ForeColor = Color.White,
            Font = new Font("Segoe UI", 26, FontStyle.Bold), Margin = new Padding(0, 0, 0, 17)
        });
        detail = new Label {
            Text = "실시간 모니터에 연결하는 중입니다.", AutoSize = true,
            MaximumSize = new Size(510, 0), ForeColor = Color.FromArgb(185, 205, 211),
            Font = new Font("Malgun Gothic", 11), Margin = new Padding(2, 0, 0, 18)
        };
        body.Controls.Add(detail);
        retry = new Button {
            Text = "다시 연결", AutoSize = true, Visible = false, FlatStyle = FlatStyle.Flat,
            BackColor = Color.FromArgb(38, 108, 107), ForeColor = Color.White,
            Font = new Font("Malgun Gothic", 10), Padding = new Padding(12, 5, 12, 5)
        };
        retry.FlatAppearance.BorderSize = 0;
        retry.Click += async delegate { await Connect(); };
        body.Controls.Add(retry);
        var center = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 1, RowCount = 1 };
        center.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        center.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        center.Controls.Add(body, 0, 0);
        statusPanel.Controls.Add(center);
        dashboardHost = new Panel { Dock = DockStyle.Fill, BackColor = Color.FromArgb(17, 15, 17) };
        dashboardHost.Controls.Add(statusPanel);
        Controls.Add(dashboardHost);

        var caption = new Panel { Dock = DockStyle.Top, Height = 63, BackColor = BackColor };
        caption.Paint += delegate(object sender, PaintEventArgs e)
        {
            int width = caption.ClientSize.Width;
            int height = caption.ClientSize.Height;
            if (width == 0 || height == 0) return;
            int plateWidth = Math.Min(580, width - 260);
            if (plateWidth < 160) return;
            int left = (width - plateWidth) / 2;
            int right = left + plateWidth;
            int joint = height - 24;
            int foot = height - 7;
            var plate = new[] {
                new Point(left + 28, 5), new Point(right - 35, 5),
                new Point(right, joint), new Point(right - 22, foot),
                new Point(left + 18, foot), new Point(left, joint)
            };
            e.Graphics.SmoothingMode = System.Drawing.Drawing2D.SmoothingMode.AntiAlias;
            using (var shell = new System.Drawing.Drawing2D.LinearGradientBrush(
                caption.ClientRectangle, Color.FromArgb(17, 15, 17), Color.FromArgb(47, 25, 28), 0f))
            using (var fill = new System.Drawing.Drawing2D.LinearGradientBrush(
                new Rectangle(left, 0, plateWidth, height), Color.FromArgb(21, 16, 18), Color.FromArgb(35, 23, 26), 90f))
            using (var edge = new Pen(Color.FromArgb(112, 48, 55)))
            using (var accent = new Pen(Color.FromArgb(192, 64, 75), 2))
            {
                e.Graphics.FillRectangle(shell, caption.ClientRectangle);
                e.Graphics.DrawLines(edge, new[] {
                    new Point(0, height - 12), new Point(21, joint),
                    new Point(left - 12, joint), new Point(left + 10, foot + 4),
                    new Point(right - 13, foot + 4), new Point(right + 10, joint),
                    new Point(width, joint)
                });
                e.Graphics.FillPolygon(fill, plate);
                e.Graphics.DrawPolygon(edge, plate);
                e.Graphics.DrawLines(accent, new[] { plate[1], plate[2], plate[3], new Point(right - 67, foot) });
                e.Graphics.DrawLines(accent, new[] { plate[0], plate[5], plate[4], new Point(left + 52, foot) });
                e.Graphics.DrawLine(accent, right + 10, joint, Math.Min(width - 128, right + 100), joint);
            }
        };
        var badge = new PictureBox {
            Image = Icon.ToBitmap(), SizeMode = PictureBoxSizeMode.Zoom,
            Location = new Point(25, 15), Size = new Size(25, 25), BackColor = Color.Transparent
        };
        var product = new Label {
            Text = "LogGuard AI", ForeColor = Color.FromArgb(237, 247, 247),
            AutoSize = true, Location = new Point(55, 13), BackColor = Color.Transparent,
            Font = new Font("Segoe UI", 17, FontStyle.Bold)
        };
        var commands = new FlowLayoutPanel {
            Dock = DockStyle.Right, FlowDirection = FlowDirection.LeftToRight, WrapContents = false,
            Width = 120, BackColor = Color.Transparent, Padding = new Padding(0, 4, 0, 0), Margin = new Padding(0)
        };
        var minimize = CaptionButton("최소화", 0);
        maximizeButton = CaptionButton("최대화", 1);
        var close = CaptionButton("닫기", 2);
        minimize.Click += delegate { WindowState = FormWindowState.Minimized; };
        maximizeButton.Click += delegate { ToggleMaximize(); };
        close.Click += delegate { Close(); };
        commands.Controls.AddRange(new Control[] { minimize, maximizeButton, close });
        foreach (Control surface in new Control[] { caption, badge, product })
            surface.MouseDown += DragCaption;
        caption.Controls.Add(badge);
        caption.Controls.Add(product);
        caption.Controls.Add(commands);
        Controls.Add(caption);
        EventHandler positionBrand = delegate
        {
            int brandWidth = badge.Width + 9 + product.Width;
            int left = (caption.ClientSize.Width - brandWidth) / 2;
            badge.Left = left;
            product.Left = left + badge.Width + 9;
            caption.Invalidate();
        };
        caption.SizeChanged += positionBrand;
        positionBrand(caption, EventArgs.Empty);
        Resize += delegate {
            bool maximized = WindowState == FormWindowState.Maximized;
            maximizeButton.Invalidate();
            maximizeButton.AccessibleName = maximized ? "복원" : "최대화";
        };

        // Create the handle before a second launch can request activation.
        var windowHandle = Handle;
        activation = ThreadPool.RegisterWaitForSingleObject(wake, delegate(object state, bool timedOut)
        {
            try { BeginInvoke(new Action(RestoreWindow)); }
            catch (InvalidOperationException) { }
        }, null, Timeout.Infinite, false);
        Shown += async delegate { await Connect(); };
    }

    private Button CaptionButton(string name, int command)
    {
        var button = new Button {
            AccessibleName = name, Size = new Size(38, 46),
            Margin = new Padding(0, 1, 0, 0), FlatStyle = FlatStyle.Flat,
            BackColor = Color.Transparent, ForeColor = Color.FromArgb(243, 230, 232),
            UseVisualStyleBackColor = false
        };
        button.FlatAppearance.BorderSize = 0;
        button.FlatAppearance.MouseOverBackColor = command == 2
            ? Color.FromArgb(145, 42, 54) : Color.FromArgb(51, 30, 35);
        button.Paint += delegate(object sender, PaintEventArgs e)
        {
            int x = button.ClientSize.Width / 2;
            int y = button.ClientSize.Height / 2;
            using (var pen = new Pen(button.ForeColor, 1.3f))
            {
                e.Graphics.SmoothingMode = System.Drawing.Drawing2D.SmoothingMode.AntiAlias;
                if (command == 0)
                    e.Graphics.DrawLine(pen, x - 5, y + 3, x + 5, y + 3);
                else if (command == 1)
                {
                    if (WindowState == FormWindowState.Maximized)
                    {
                        e.Graphics.DrawLines(pen, new[] { new Point(x - 2, y - 5), new Point(x + 5, y - 5), new Point(x + 5, y + 2) });
                        e.Graphics.DrawRectangle(pen, x - 5, y - 2, 7, 7);
                    }
                    else
                        e.Graphics.DrawRectangle(pen, x - 4, y - 4, 8, 8);
                }
                else
                {
                    e.Graphics.DrawLine(pen, x - 4, y - 4, x + 4, y + 4);
                    e.Graphics.DrawLine(pen, x - 4, y + 4, x + 4, y - 4);
                }
            }
        };
        return button;
    }

    private void ToggleMaximize()
    {
        WindowState = WindowState == FormWindowState.Maximized
            ? FormWindowState.Normal : FormWindowState.Maximized;
    }

    [DllImport("user32.dll")]
    private static extern bool ReleaseCapture();

    [DllImport("user32.dll")]
    private static extern IntPtr SendMessage(IntPtr window, int message, IntPtr wParam, IntPtr lParam);

    private void DragCaption(object sender, MouseEventArgs e)
    {
        if (e.Button != MouseButtons.Left) return;
        if (e.Clicks == 2) { ToggleMaximize(); return; }
        ReleaseCapture();
        Point screen = ((Control)sender).PointToScreen(e.Location);
        int packed = (screen.X & 0xffff) | (screen.Y << 16);
        SendMessage(Handle, 0x00A1, new IntPtr(2), new IntPtr(packed));
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct WindowBounds
    {
        public Point Reserved, MaxSize, MaxPosition, MinTrackSize, MaxTrackSize;
    }

    protected override void WndProc(ref Message m)
    {
        // Lay out our caption inside the window while retaining the system resize styles.
        if (m.Msg == 0x0083)
        {
            m.Result = IntPtr.Zero;
            return;
        }
        base.WndProc(ref m);
        if (m.Msg == 0x0024)
        {
            var bounds = (WindowBounds)Marshal.PtrToStructure(m.LParam, typeof(WindowBounds));
            var display = Screen.FromHandle(m.HWnd);
            Rectangle area = display.WorkingArea;
            bounds.MaxPosition = new Point(area.Left - display.Bounds.Left, area.Top - display.Bounds.Top);
            bounds.MaxSize = new Point(area.Width, area.Height);
            Marshal.StructureToPtr(bounds, m.LParam, false);
        }
        if (m.Msg != 0x0084 || WindowState != FormWindowState.Normal || m.Result.ToInt32() != 1) return;
        int packed = unchecked((int)m.LParam.ToInt64());
        Point point = PointToClient(new Point((short)(packed & 0xffff), (short)(packed >> 16)));
        int edge = 7;
        bool left = point.X < edge, right = point.X >= ClientSize.Width - edge;
        bool top = point.Y < edge, bottom = point.Y >= ClientSize.Height - edge;
        int hit = top ? (left ? 13 : right ? 14 : 12)
            : bottom ? (left ? 16 : right ? 17 : 15) : left ? 10 : right ? 11 : 1;
        m.Result = new IntPtr(hit);
    }

    private void RestoreWindow()
    {
        if (WindowState == FormWindowState.Minimized) WindowState = FormWindowState.Normal;
        Show();
        Activate();
    }

    private bool IsLocalPage(string value)
    {
        Uri address;
        return Uri.TryCreate(value, UriKind.Absolute, out address) &&
            address.Scheme == home.Scheme && address.Host == home.Host && address.Port == home.Port;
    }

    private async Task<bool> MonitorIsReady()
    {
        try
        {
            string content = await client.GetStringAsync(new Uri(home, "api/app"));
            var info = new JavaScriptSerializer().Deserialize<System.Collections.Generic.Dictionary<string, object>>(content);
            object app;
            return info != null && info.TryGetValue("app", out app) && (string)app == "LogGuard AI Realtime";
        }
        catch (HttpRequestException) { return false; }
        catch (TaskCanceledException) { return false; }
        catch (ArgumentException) { return false; }
        catch (InvalidOperationException) { return false; }
    }

    private async Task EnsureMonitor()
    {
        if (await MonitorIsReady()) return;
        if (!File.Exists(Path.Combine(root, "outputs", "v2", "models", "nlp_context.pt")))
            throw new InvalidOperationException("v2 모델 파일(nlp_context.pt)이 없습니다. 모델이 포함된 LogGuard AI 실행 폴더에서 열어 주세요.");
        if (!File.Exists(Path.Combine(root, ".venv", "Scripts", "python.exe")))
            throw new InvalidOperationException("실행 환경이 준비되지 않았습니다. LogGuard_AI_설치.cmd를 실행한 뒤 다시 연결하세요.");
        string launcher = Path.Combine(root, "run_monitor.ps1");
        string powershell = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.System),
            "WindowsPowerShell", "v1.0", "powershell.exe");
        var startup = new ProcessStartInfo(powershell,
            "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File \"" + launcher + "\" -Background -Port " + home.Port)
        {
            WorkingDirectory = root,
            UseShellExecute = false,
            CreateNoWindow = true
        };
        using (Process child = Process.Start(startup))
        {
            var timer = Stopwatch.StartNew();
            while (timer.Elapsed < TimeSpan.FromSeconds(45))
            {
                lifetime.Token.ThrowIfCancellationRequested();
                if (await MonitorIsReady()) return;
                if (child.HasExited) break;
                await Task.Delay(250, lifetime.Token);
            }
        }
        throw new InvalidOperationException("감시 서비스에 연결하지 못했습니다. work\\monitor_boot의 실행 로그를 확인하세요.");
    }

    private async Task Connect()
    {
        retry.Visible = false;
        detail.Text = "실시간 모니터에 연결하는 중입니다.";
        try
        {
            await EnsureMonitor();
            lifetime.Token.ThrowIfCancellationRequested();
            var userData = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "LogGuard AI", "WebView2", profile);
            var environment = await CoreWebView2Environment.CreateAsync(null, userData);
            lifetime.Token.ThrowIfCancellationRequested();
            view = new WebView2 { Dock = DockStyle.Fill, DefaultBackgroundColor = Color.FromArgb(17, 15, 17), Visible = false };
            dashboardHost.Controls.Add(view);
            await view.EnsureCoreWebView2Async(environment);
            lifetime.Token.ThrowIfCancellationRequested();

            var core = view.CoreWebView2;
            core.Settings.AreDevToolsEnabled = false;
            core.Settings.AreDefaultContextMenusEnabled = false;
            core.Settings.AreBrowserAcceleratorKeysEnabled = false;
            core.Settings.IsStatusBarEnabled = false;
            core.Settings.IsZoomControlEnabled = false;
            core.NavigationStarting += delegate(object sender, CoreWebView2NavigationStartingEventArgs e)
            {
                e.Cancel = !IsLocalPage(e.Uri);
            };
            core.NewWindowRequested += delegate(object sender, CoreWebView2NewWindowRequestedEventArgs e)
            {
                e.Handled = true;
            };
            await core.AddScriptToExecuteOnDocumentCreatedAsync(
                "document.addEventListener('DOMContentLoaded', () => document.documentElement.classList.add('desktop-app'));");
            lifetime.Token.ThrowIfCancellationRequested();
            view.Visible = true;
            view.BringToFront();
            core.Navigate(home.AbsoluteUri);
        }
        catch (Exception error)
        {
            if (lifetime.IsCancellationRequested) return;
            if (view != null)
            {
                dashboardHost.Controls.Remove(view);
                view.Dispose();
                view = null;
            }
            detail.Text = error is WebView2RuntimeNotFoundException
                ? "Microsoft Edge WebView2 Runtime을 설치한 뒤 다시 연결하세요." : error.Message;
            retry.Visible = true;
        }
    }

    private const int DwmImmersiveDarkMode = 20;
    private const int DwmWindowCornerPreference = 33;
    private const int DwmBorderColor = 34;
    private const int DwmCaptionColor = 35;
    private const int DwmTextColor = 36;
    private const int DwmDoNotRound = 1;

    [DllImport("dwmapi.dll")]
    private static extern int DwmSetWindowAttribute(IntPtr window, int attribute, ref int value, int size);

    protected override void OnHandleCreated(EventArgs e)
    {
        base.OnHandleCreated(e);

        // Keep the system frame, buttons, Snap and keyboard shortcuts.
        SetFrameAttribute(DwmImmersiveDarkMode, 1);
        SetFrameAttribute(DwmCaptionColor, ColorTranslator.ToWin32(Color.FromArgb(17, 15, 17)));
        SetFrameAttribute(DwmTextColor, ColorTranslator.ToWin32(Color.FromArgb(237, 247, 247)));
        SetFrameAttribute(DwmBorderColor, ColorTranslator.ToWin32(Color.FromArgb(88, 43, 48)));
        SetFrameAttribute(DwmWindowCornerPreference, DwmDoNotRound);
    }

    private void SetFrameAttribute(int attribute, int value)
    {
        // Windows versions that do not support an attribute retain their native fallback.
        DwmSetWindowAttribute(Handle, attribute, ref value, sizeof(int));
    }

    protected override void OnFormClosed(FormClosedEventArgs e)
    {
        lifetime.Cancel();
        activation.Unregister(null);
        client.Dispose();
        base.OnFormClosed(e);
    }
}

