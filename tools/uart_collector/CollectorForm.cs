using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Threading.Tasks;
using System.Windows.Forms;

namespace ElectronicNose
{
    internal sealed class CollectorForm : Form
    {
        private const int PreviewLimit = 200;
        private readonly ConcurrentQueue<Action> updates = new ConcurrentQueue<Action>();
        private readonly Timer pump = new Timer { Interval = 80 };
        private readonly TextBox port = new TextBox { Text = "COM3", Width = 80 };
        private readonly Button connection = MakeButton("Connect");
        private readonly Button start = MakeButton("Start Saving");
        private readonly Button pause = MakeButton("Pause Saving");
        private readonly Button finish = MakeButton("Finish Saving");
        private readonly Button openHistory = MakeButton("Open CSV / Log");
        private readonly Button exportHistory = MakeButton("Export CSV");
        private readonly Label status = MakeLabel();
        private readonly Label pathLabel = MakeLabel();
        private readonly Label counts = MakeLabel();
        private readonly Label diagnostic = MakeLabel();
        private readonly Label historyStatus = MakeLabel();
        private readonly Label historyPath = MakeLabel();
        private readonly DataGridView liveGrid = MakeGrid();
        private readonly DataGridView historyGrid = MakeGrid();
        private Process reader;
        private bool connected;
        private bool disconnecting;
        private CsvCapture capture;
        private long captureSince;
        private int received;
        private int skipped;
        private int saved;
        private string historySource;
        private bool historyBusy;

        internal CollectorForm()
        {
            Text = "Electronic Nose - Data Collector";
            Font = new Font("Segoe UI", 10f);
            StartPosition = FormStartPosition.CenterScreen;
            ClientSize = new Size(1090, 680);
            MinimumSize = new Size(900, 560);
            BackColor = Color.FromArgb(242, 246, 250);
            AutoScaleMode = AutoScaleMode.Dpi;

            var layout = MakeLayout(70, -1);
            layout.Padding = new Padding(20, 12, 20, 16);
            var title = new Label
            {
                Text = "Electronic Nose Data Collector\nFour voltage channels, temperature and humidity",
                Dock = DockStyle.Fill,
                Font = new Font(Font.FontFamily, 14f, FontStyle.Bold),
                ForeColor = Color.FromArgb(24, 43, 64)
            };
            layout.Controls.Add(title, 0, 0);
            var tabs = new TabControl { Dock = DockStyle.Fill };
            var live = new TabPage("Live Capture") { BackColor = Color.White };
            var history = new TabPage("History") { BackColor = Color.White };
            tabs.TabPages.Add(live);
            tabs.TabPages.Add(history);
            layout.Controls.Add(tabs, 0, 1);
            Controls.Add(layout);

            var liveLayout = MakeLayout(43, 43, 27, 26, 27, -1, 33);
            liveLayout.Padding = new Padding(12);
            liveLayout.Controls.Add(Row(new Label { Text = "Port", AutoSize = true, Margin = new Padding(0, 8, 4, 0) },
                port, connection, new Label { Text = "115200 · 8N1 · No flow control", AutoSize = true, Margin = new Padding(12, 8, 0, 0) }), 0, 0);
            liveLayout.Controls.Add(Row(start, pause, finish), 0, 1);
            liveLayout.Controls.Add(status, 0, 2);
            liveLayout.Controls.Add(pathLabel, 0, 3);
            liveLayout.Controls.Add(counts, 0, 4);
            liveLayout.Controls.Add(liveGrid, 0, 5);
            liveLayout.Controls.Add(diagnostic, 0, 6);
            live.Controls.Add(liveLayout);

            var historyLayout = MakeLayout(43, 27, 27, -1, 30);
            historyLayout.Padding = new Padding(12);
            historyLayout.Controls.Add(Row(openHistory, exportHistory), 0, 0);
            historyLayout.Controls.Add(historyPath, 0, 1);
            historyLayout.Controls.Add(historyStatus, 0, 2);
            historyLayout.Controls.Add(historyGrid, 0, 3);
            var historyTip = MakeLabel();
            historyTip.Text = "Preview shows the latest 200 rows. Export includes all valid rows in the file.";
            historyLayout.Controls.Add(historyTip, 0, 4);
            history.Controls.Add(historyLayout);

            pathLabel.Text = "No output file selected";
            diagnostic.Text = "Close any terminal using COM3, then click Connect.";
            historyPath.Text = "No file opened";
            historyStatus.Text = "Supports capture CSV files, raw UART CSV / BIN files and terminal logs.";
            connection.Click += delegate { if (reader == null) Connect(); else Disconnect(); };
            start.Click += delegate { BeginSaving(); };
            pause.Click += delegate { DrainUpdates(); captureSince = 0; UpdateStatus(); };
            finish.Click += delegate { DrainUpdates(); EndSaving(); UpdateStatus(); };
            openHistory.Click += delegate { OpenHistory(); };
            exportHistory.Click += delegate { ExportHistory(); };
            FormClosing += delegate
            {
                pump.Stop();
                DrainUpdates();
                EndSaving();
                if (reader != null) Program.StopReader(reader);
            };
            pump.Tick += delegate { DrainUpdates(); };
            pump.Start();
            UpdateStatus();
        }

        private static Button MakeButton(string text)
        {
            return new Button { Text = text, Width = 137, Height = 34, Margin = new Padding(0, 0, 8, 0) };
        }

        private static Label MakeLabel()
        {
            return new Label { Dock = DockStyle.Fill, AutoEllipsis = true, TextAlign = ContentAlignment.MiddleLeft };
        }

        private static TableLayoutPanel MakeLayout(params int[] rowHeights)
        {
            var panel = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 1, RowCount = rowHeights.Length };
            panel.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
            foreach (int height in rowHeights)
                panel.RowStyles.Add(height < 0 ? new RowStyle(SizeType.Percent, 100) : new RowStyle(SizeType.Absolute, height));
            return panel;
        }

        private static FlowLayoutPanel Row(params Control[] controls)
        {
            var panel = new FlowLayoutPanel { Dock = DockStyle.Fill, WrapContents = false, Margin = new Padding(0) };
            panel.Controls.AddRange(controls);
            return panel;
        }

        private static DataGridView MakeGrid()
        {
            var grid = new DataGridView
            {
                Dock = DockStyle.Fill, ReadOnly = true, AllowUserToAddRows = false, AllowUserToDeleteRows = false,
                AllowUserToResizeRows = false, RowHeadersVisible = false, MultiSelect = false,
                BackgroundColor = Color.White, AutoSizeColumnsMode = DataGridViewAutoSizeColumnsMode.Fill,
                SelectionMode = DataGridViewSelectionMode.FullRowSelect
            };
            grid.AlternatingRowsDefaultCellStyle.BackColor = Color.FromArgb(240, 246, 253);
            string[] names = { "CH0 MQ-3B (mV)", "CH1 MQ135 (mV)", "CH2 MQ136 (mV)", "CH3 MQ138 (mV)", "Temp (°C)", "Humidity (%RH)" };
            for (int i = 0; i < names.Length; i++)
            {
                grid.Columns.Add("field" + i, names[i]);
                grid.Columns[i].SortMode = DataGridViewColumnSortMode.NotSortable;
            }
            return grid;
        }

        private void DrainUpdates()
        {
            Action update;
            for (int i = 0; i < 250 && updates.TryDequeue(out update); i++) update();
        }

        private void UpdateStatus()
        {
            connection.Text = reader == null ? "Connect" : "Disconnect";
            connection.Enabled = !disconnecting;
            port.Enabled = reader == null;
            start.Text = capture == null ? "Start Saving" : "Resume Saving";
            start.Enabled = connected && !disconnecting && captureSince == 0;
            pause.Enabled = captureSince != 0;
            finish.Enabled = capture != null;
            string serialStatus = disconnecting ? "Disconnecting" : connected ? "Port connected" : reader != null ? "Connecting" : "Port disconnected";
            string captureStatus = captureSince != 0 ? "Saving" : capture != null ? "Saving paused" : "Ready to save";
            status.Text = serialStatus + "   ·   " + captureStatus;
            status.ForeColor = captureSince != 0 ? Color.FromArgb(23, 112, 67) : Color.FromArgb(35, 65, 96);
            counts.Text = string.Format("Valid readings: {0}    ·    Invalid rows skipped: {1}    ·    Rows saved (current / last file): {2}", received, skipped, saved);
            openHistory.Enabled = !historyBusy;
            exportHistory.Enabled = historySource != null && !historyBusy;
        }

        private void Connect()
        {
            Process next = null;
            try
            {
                next = Program.MakeReader(port.Text.Trim().ToUpperInvariant(), 0);
                next.OutputDataReceived += delegate(object sender, DataReceivedEventArgs e)
                {
                    if (e.Data == null) return;
                    long arrival = Stopwatch.GetTimestamp();
                    updates.Enqueue(delegate { if (reader == next) HandleLine(e.Data, arrival); });
                };
                next.ErrorDataReceived += delegate(object sender, DataReceivedEventArgs e)
                {
                    if (e.Data != null) updates.Enqueue(delegate { if (reader == next) HandleDiagnostic(e.Data); });
                };
                next.Start();
                reader = next;
                received = skipped = 0;
                liveGrid.Rows.Clear();
                diagnostic.Text = "Opening serial port…";
                next.BeginOutputReadLine();
                next.BeginErrorReadLine();
                Task.Run(delegate
                {
                    next.WaitForExit();
                    int exitCode = next.ExitCode;
                    updates.Enqueue(delegate
                    {
                        if (reader == next)
                        {
                            EndSaving();
                            if (disconnecting) diagnostic.Text = "Disconnected. The port is available to other applications.";
                            else if (connected) diagnostic.Text = "Serial reader stopped. Exit code: " + exitCode + ".";
                            reader = null;
                            connected = disconnecting = false;
                            UpdateStatus();
                        }
                        next.Dispose();
                    });
                });
            }
            catch (Exception error)
            {
                reader = null;
                if (next != null) { Program.StopReader(next); next.Dispose(); }
                ShowError(error);
            }
            UpdateStatus();
        }

        private void HandleDiagnostic(string line)
        {
            if (disconnecting) return;
            if (line.StartsWith("Opened ", StringComparison.Ordinal))
            {
                connected = true;
                diagnostic.Text = "Serial port opened. Waiting for sensor data.";
            }
            else if (line.StartsWith("Cannot open ", StringComparison.Ordinal))
                diagnostic.Text = "Cannot open serial port. Check the adapter and close other applications using the port.";
            else if (line.StartsWith("Waiting:", StringComparison.Ordinal))
                diagnostic.Text = "No UART bytes received. Check PCB power and wiring.";
            else if (line.StartsWith("Serial line error", StringComparison.Ordinal) ||
                     line.StartsWith("Serial read failed", StringComparison.Ordinal) ||
                     line.StartsWith("Error:", StringComparison.Ordinal)) diagnostic.Text = line;
            UpdateStatus();
        }

        private void HandleLine(string line, long arrival)
        {
            if (disconnecting) return;
            string[] row;
            LineKind kind = CaptureData.Decode(line, false, out row);
            if (kind == LineKind.Other) return;
            if (kind == LineKind.Invalid)
            {
                skipped++;
                UpdateStatus();
                return;
            }

            received++;
            if (received == 1) diagnostic.Text = "Receiving valid sensor data. Newest readings appear at the top.";
            if (liveGrid.Rows.Count >= PreviewLimit) liveGrid.Rows.RemoveAt(liveGrid.Rows.Count - 1);
            liveGrid.Rows.Insert(0, row);
            if (captureSince != 0 && arrival >= captureSince)
            {
                try { capture.Write(row); saved++; }
                catch (IOException error) { EndSaving(); ShowError(error); }
            }
            UpdateStatus();
        }

        private void BeginSaving()
        {
            if (!connected || disconnecting) return;
            if (capture == null)
            {
                try
                {
                    Directory.CreateDirectory(Program.DataDirectory);
                    using (var dialog = NewCsvDialog(Program.DataDirectory, "banana_" + DateTime.Now.ToString("yyyyMMdd_HHmmss") + ".csv"))
                    {
                        if (dialog.ShowDialog(this) != DialogResult.OK || !connected || disconnecting) return;
                        OpenCapture(dialog.FileName);
                    }
                }
                catch (Exception error) { ShowError(error); return; }
            }
            captureSince = Stopwatch.GetTimestamp();
            UpdateStatus();
        }

        private void OpenCapture(string path)
        {
            capture = new CsvCapture(path, true);
            saved = 0;
            pathLabel.Text = path;
        }

        private void EndSaving()
        {
            captureSince = 0;
            CsvCapture active = capture;
            capture = null;
            if (active == null) return;
            try { active.Dispose(); }
            catch (IOException error) { ShowError(error); }
        }

        private void Disconnect()
        {
            EndSaving();
            disconnecting = true;
            Program.StopReader(reader);
            UpdateStatus();
        }

        private void OpenHistory()
        {
            using (var dialog = new OpenFileDialog
            {
                Title = "Open Capture CSV or UART Log",
                InitialDirectory = Path.Combine(Program.Workspace, "logs"),
                Filter = "CSV and UART logs (*.csv;*.log;*.bin;*.txt)|*.csv;*.log;*.bin;*.txt|All files (*.*)|*.*"
            })
            {
                if (dialog.ShowDialog(this) != DialogResult.OK) return;
                string path = dialog.FileName;
                historySource = null;
                historyGrid.Rows.Clear();
                historyPath.Text = path;
                historyStatus.Text = "Reading file…";
                RunHistory(delegate
                {
                    var preview = new Queue<string[]>(PreviewLimit);
                    int rejected;
                    int count = CaptureData.ReadHistory(path, delegate(string[] row)
                    {
                        if (preview.Count == PreviewLimit) preview.Dequeue();
                        preview.Enqueue(row);
                    }, out rejected);
                    return delegate
                    {
                        foreach (string[] row in preview) historyGrid.Rows.Add(row);
                        historySource = count > 0 ? path : null;
                        historyStatus.Text = string.Format("Valid rows: {0}    ·    Invalid rows skipped: {1}", count, rejected);
                    };
                });
            }
        }

        private void ExportHistory()
        {
            string source = historySource;
            using (var dialog = NewCsvDialog(Path.GetDirectoryName(source), Path.GetFileNameWithoutExtension(source) + "_features.csv"))
            {
                if (dialog.ShowDialog(this) != DialogResult.OK) return;
                string target = dialog.FileName;
                RunHistory(delegate
                {
                    int rejected;
                    int count = CaptureData.ConvertHistory(source, target, out rejected);
                    return delegate { historyStatus.Text = "Exported " + count + " rows to " + target; };
                });
            }
        }

        private void RunHistory(Func<Action> operation)
        {
            historyBusy = true;
            UpdateStatus();
            Task.Run(delegate
            {
                Action display;
                try { display = operation(); }
                catch (Exception error) { display = delegate { historyStatus.Text = error.Message; ShowError(error); }; }
                updates.Enqueue(delegate { historyBusy = false; display(); UpdateStatus(); });
            });
        }

        private static SaveFileDialog NewCsvDialog(string directory, string filename)
        {
            return new SaveFileDialog { Title = "Save to a New CSV File", Filter = "CSV (*.csv)|*.csv", DefaultExt = "csv",
                AddExtension = true, OverwritePrompt = false, InitialDirectory = directory, FileName = filename };
        }

        private void ShowError(Exception error)
        {
            MessageBox.Show(this, error.Message, "Data Collector", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }
}
