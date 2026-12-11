using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.Threading.Tasks;
using System.Windows.Forms;
using System.Windows.Forms.DataVisualization.Charting;

namespace ElectronicNose
{
    internal sealed class DetectorForm : Form
    {
        private const int ReadingLimit = 200;
        private const int VoltageChannels = 4;
        private const string FilteredSeries = "CH0 平滑";
        private static readonly CultureInfo Invariant = CultureInfo.InvariantCulture;
        private static readonly Color Ink = Color.FromArgb(25, 48, 72);
        private static readonly Color Blue = Color.FromArgb(24, 97, 153);
        private static readonly Color Muted = Color.FromArgb(76, 98, 122);
        private static readonly Color Green = Color.FromArgb(22, 110, 71);
        private static readonly Color Amber = Color.FromArgb(151, 89, 16);
        private static readonly Color Red = Color.FromArgb(166, 53, 40);
        private readonly ConcurrentQueue<Action> updates = new ConcurrentQueue<Action>();
        private readonly Timer pump = new Timer { Interval = 80 };
        private readonly TextBox port = new TextBox { Text = "COM3", Width = 76 };
        private readonly ComboBox fruit = new ComboBox
        {
            DropDownStyle = ComboBoxStyle.DropDownList, Width = 78, Margin = new Padding(0, 5, 8, 0)
        };
        private readonly Button connect = Button("连接串口");
        private readonly Button start = Button("开始");
        private readonly Button finish = Button("结束并判定");
        private readonly Label serial = Label("等待连接");
        private readonly Label prompt = Label("连接串口并收到数据后可以开始。");
        private readonly Label current = Label("等待读数");
        private readonly Label verdict = Label("等待检测");
        private readonly Label detail = Label("本轮结果在点击结束后显示。");
        private readonly Label file = Label("");
        private readonly Chart chart = MakeChart();
        private readonly DataGridView readings = MakeReadingsGrid();
        private readonly Label diagnostic = Label("连接串口后，读数表会持续刷新。");

        private Process reader;
        private bool ready;
        private bool hasReading;
        private bool disconnecting;
        private bool evaluating;
        private long captureStart;
        private long captureEnd;
        private List<DetectorReading> samples;
        private bool brokenTiming;
        private string captureFruit = "banana";

        private string SelectedFruit
        {
            get { return fruit.SelectedIndex == 1 ? "apple" : "banana"; }
        }

        internal DetectorForm()
        {
            Text = "电子鼻 · 水果检测";
            Font = new Font("Microsoft YaHei UI", 10f);
            StartPosition = FormStartPosition.CenterScreen;
            AutoScaleMode = AutoScaleMode.Dpi;
            ClientSize = new Size(1060, 710);
            MinimumSize = new Size(880, 675);
            BackColor = Color.FromArgb(238, 244, 250);

            var page = MakeLayout(new RowStyle(SizeType.Absolute, 50), new RowStyle(SizeType.Absolute, 44),
                new RowStyle(SizeType.Percent, 66), new RowStyle(SizeType.Absolute, 30),
                new RowStyle(SizeType.Percent, 34), new RowStyle(SizeType.Absolute, 25));
            page.Padding = new Padding(16, 10, 16, 14);
            var title = Label("水果状态检测");
            title.Font = new Font(Font.FontFamily, 21f, FontStyle.Bold);
            page.Controls.Add(title, 0, 0);
            fruit.Items.AddRange(new object[] { "香蕉", "苹果" });
            fruit.SelectedIndex = 0;
            page.Controls.Add(Row(new Label { Text = "串口", AutoSize = true, Margin = new Padding(0, 8, 8, 0) },
                port, connect, new Label { Text = "115200 · 8N1", AutoSize = true, Margin = new Padding(5, 8, 8, 0) },
                new Label { Text = "水果", AutoSize = true, Margin = new Padding(0, 8, 6, 0) }, fruit, serial), 0, 1);
            port.Margin = new Padding(0, 5, 9, 0);
            serial.AutoSize = true;
            serial.Margin = new Padding(8, 8, 0, 0);
            serial.ForeColor = Muted;

            var body = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 2, RowCount = 1, Margin = new Padding(0) };
            body.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 33));
            body.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 67));
            var action = MakeLayout(new RowStyle(SizeType.Absolute, 31), new RowStyle(SizeType.Absolute, 42),
                new RowStyle(SizeType.Absolute, 56), new RowStyle(SizeType.Absolute, 26), new RowStyle(SizeType.Percent, 100));
            action.Margin = new Padding(0, 0, 12, 0);
            action.Padding = new Padding(13, 7, 13, 9);
            action.BackColor = Color.White;
            action.Controls.Add(Heading("本轮采集"), 0, 0);
            action.Controls.Add(Row(start, finish), 0, 1);
            action.Controls.Add(prompt, 0, 2);
            action.Controls.Add(Heading("最新有效读数"), 0, 3);
            current.TextAlign = ContentAlignment.TopLeft;
            action.Controls.Add(current, 0, 4);
            body.Controls.Add(action, 0, 0);

            var result = MakeLayout(new RowStyle(SizeType.Absolute, 43), new RowStyle(SizeType.Absolute, 62),
                new RowStyle(SizeType.Percent, 100), new RowStyle(SizeType.Absolute, 27));
            result.Padding = new Padding(12, 6, 12, 5);
            result.BackColor = Color.White;
            verdict.Font = new Font(Font.FontFamily, 19f, FontStyle.Bold);
            verdict.ForeColor = Blue;
            detail.ForeColor = Muted;
            result.Controls.Add(verdict, 0, 0);
            result.Controls.Add(detail, 0, 1);
            result.Controls.Add(chart, 0, 2);
            result.Controls.Add(file, 0, 3);
            body.Controls.Add(result, 1, 0);
            page.Controls.Add(body, 0, 2);
            page.Controls.Add(Heading("UART 实时读数 · 最新在上"), 0, 3);
            page.Controls.Add(readings, 0, 4);
            diagnostic.ForeColor = Muted;
            page.Controls.Add(diagnostic, 0, 5);
            Controls.Add(page);

            connect.Click += delegate { if (reader == null) Connect(); else Disconnect(); };
            start.Click += delegate { StartCapture(); };
            finish.Click += delegate { FinishCapture(); };
            fruit.SelectedIndexChanged += delegate { ChangeFruit(); };
            pump.Tick += delegate { DrainUpdates(); };
            pump.Start();
            UpdateButtons();
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing)
            {
                pump.Dispose();
                if (reader != null) Detection.Stop(reader);
            }
            base.Dispose(disposing);
        }

        private void Connect()
        {
            Process next = null;
            try
            {
                next = Detection.CreateReader(port.Text.Trim().ToUpperInvariant());
                next.OutputDataReceived += delegate(object sender, DataReceivedEventArgs e)
                {
                    if (e.Data == null) return;
                    long arrival = Stopwatch.GetTimestamp();
                    updates.Enqueue(delegate { if (reader == next && !disconnecting) Receive(e.Data, arrival); });
                };
                next.ErrorDataReceived += delegate(object sender, DataReceivedEventArgs e)
                {
                    if (e.Data != null)
                        updates.Enqueue(delegate { if (reader == next) Diagnose(e.Data); });
                };
                next.Start();
                reader = next;
                ready = hasReading = false;
                current.Text = "等待读数";
                readings.Rows.Clear();
                serial.Text = "正在打开串口";
                diagnostic.Text = "正在打开串口…";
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
                            if (captureStart != 0) CancelCapture();
                            if (ready || disconnecting) serial.Text = "串口已断开";
                            diagnostic.Text = disconnecting || exitCode == 0 ? "串口已断开。"
                                : "串口读取结束，退出码 " + exitCode + "。 " + diagnostic.Text;
                            reader = null;
                            ready = hasReading = disconnecting = false;
                            UpdateButtons();
                        }
                        next.Dispose();
                    });
                });
            }
            catch (Exception error)
            {
                reader = null;
                if (next != null) { Detection.Stop(next); next.Dispose(); }
                serial.Text = "连接失败";
                diagnostic.Text = error.Message;
            }
            UpdateButtons();
        }

        private void Disconnect()
        {
            if (captureStart != 0) CancelCapture();
            disconnecting = true;
            serial.Text = "正在断开";
            Detection.Stop(reader);
            UpdateButtons();
        }

        private void Diagnose(string line)
        {
            if (disconnecting) return;
            if (line.StartsWith("Opened ", StringComparison.Ordinal))
            {
                ready = true;
                serial.Text = "串口已打开，等待数据";
                diagnostic.Text = line;
            }
            else if (line.StartsWith("Cannot open ", StringComparison.Ordinal))
            {
                serial.Text = "打开失败，请释放串口或检查接线";
                diagnostic.Text = line;
            }
            else if (line.StartsWith("Waiting:", StringComparison.Ordinal))
            {
                serial.Text = "暂未收到 UART 数据";
                diagnostic.Text = line;
            }
            else if (line.StartsWith("Serial ", StringComparison.Ordinal) ||
                line.StartsWith("Error:", StringComparison.Ordinal))
                diagnostic.Text = line;
            UpdateButtons();
        }

        private void Receive(string line, long arrival)
        {
            string[] values;
            if (CaptureData.Decode(line, false, out values) != LineKind.Sample) return;
            int separator = line.IndexOf(',');
            uint mcuMs;
            if (separator < 0 || !uint.TryParse(line.Substring(0, separator), NumberStyles.Integer, Invariant, out mcuMs)) return;

            ready = hasReading = true;
            serial.Text = "串口已连接，数据更新中";
            current.Text = string.Format("CH0    {0} mV\nCH1    {1} mV\nCH2    {2} mV\nCH3    {3} mV\n温度 {4} °C  ·  湿度 {5} %", values);
            var row = new object[values.Length + 1];
            row[0] = DateTime.Now.ToString("HH:mm:ss", Invariant);
            Array.Copy(values, 0, row, 1, values.Length);
            if (readings.Rows.Count >= ReadingLimit) readings.Rows.RemoveAt(readings.Rows.Count - 1);
            readings.Rows.Insert(0, row);
            if (captureStart != 0 && arrival >= captureStart && arrival <= captureEnd)
            {
                double seconds = (arrival - captureStart) / (double)Stopwatch.Frequency;
                if (samples.Count > 0)
                {
                    uint interval = unchecked(mcuMs - samples[samples.Count - 1].McuMs);
                    brokenTiming |= interval == 0 || interval > 3000;
                }
                samples.Add(new DetectorReading(values, mcuMs, seconds));
                for (int channel = 0; channel < VoltageChannels; channel++)
                    chart.Series[channel].Points.AddXY(seconds, int.Parse(values[channel], Invariant));
                string instruction = samples.Count < 10 ? "请保持空箱，正在记录基线。"
                    : samples.Count < 70 ? "可以放入水果。放入后建议继续录约 60 秒。"
                    : "可以点击「结束并判定」。";
                prompt.Text = instruction + "\n已采集 " + samples.Count + " 条 · " + seconds.ToString("0", Invariant) + " 秒";
            }
            UpdateButtons();
        }

        private void StartCapture()
        {
            if (!ready || !hasReading || disconnecting || evaluating || captureStart != 0) return;
            captureFruit = SelectedFruit;
            captureStart = Stopwatch.GetTimestamp();
            captureEnd = long.MaxValue;
            samples = new List<DetectorReading>();
            brokenTiming = false;
            foreach (Series series in chart.Series) series.Points.Clear();
            chart.ChartAreas[0].AxisX.StripLines.Clear();
            verdict.ForeColor = Blue;
            verdict.Text = "正在记录";
            detail.Text = "点击结束后才会运行模型。";
            file.Text = "";
            prompt.Text = "请保持空箱，正在记录基线。";
            diagnostic.Text = "本轮采集开始。";
            UpdateButtons();
        }

        private void FinishCapture()
        {
            if (captureStart == 0) return;
            captureEnd = Stopwatch.GetTimestamp();
            DrainUpdates();
            if (captureStart == 0) return;
            captureStart = 0;
            List<DetectorReading> completed = samples;
            string completedFruit = captureFruit;
            bool timingError = brokenTiming;
            diagnostic.Text = "本轮采集结束，共 " + completed.Count + " 条有效数据。";
            if (completed.Count == 0)
            {
                ShowResult(null, null, "本轮没有收到有效数据。");
                return;
            }
            evaluating = true;
            verdict.Text = "正在判定…";
            prompt.Text = "正在保存本轮数据并运行模型。";
            UpdateButtons();
            Task.Run(delegate
            {
                string saved = null;
                DetectorResult prediction = null;
                string failure = null;
                try
                {
                    saved = Detection.SaveForFruit(completed, completedFruit);
                    if (timingError) failure = "本轮串口数据有较长中断或 MCU 重启，请重测。";
                    else prediction = Detection.Predict(saved, completedFruit);
                }
                catch (Exception error) { failure = error.Message; }
                updates.Enqueue(delegate { ShowResult(saved, prediction, failure); });
            });
        }

        private void CancelCapture()
        {
            captureStart = 0;
            ShowResult(null, null, "采集期间串口断开，请重新连接后重测。");
        }

        private void ShowResult(string path, DetectorResult result, string failure)
        {
            evaluating = false;
            prompt.Text = "本轮已结束。下一轮请先取出水果，等空箱读数稳定。";
            file.Text = path == null ? "" : "已保存到 output/" + captureFruit + "_detection · " + Path.GetFileName(path);
            if (result == null)
            {
                verdict.Text = "无法判定";
                verdict.ForeColor = Red;
                detail.Text = failure;
                diagnostic.Text = "无法判定 · " + failure;
            }
            else
            {
                bool suspect = result.grade == "suspect_rotten";
                bool oxidized = result.grade == "oxidized";
                bool middle = result.grade == "normal" || result.grade == "uncertain";
                verdict.Text = suspect ? "疑似腐烂" : oxidized ? "疑似氧化" : middle ? "正常" : "新鲜";
                verdict.ForeColor = suspect ? Red : (middle || oxidized) ? Amber : Green;
                bool apple = result.fruit == "apple";
                int channels = apple ? 4 : 3;
                string modelLabel = apple ? "苹果四通道" : result.variant == "multichannel" ? "香蕉三通道" : "香蕉 CH0";
                detail.Text = string.Format(Invariant,
                    "分数 {0:0.000}  ·  {1}\n平滑峰值 CH0–{2}  {3} mV\n原始斜率 {4} mV/点",
                    result.score, modelLabel, channels - 1,
                    FormatFeatures(result, channels, "filtered_peak_mv", "0.0"),
                    FormatFeatures(result, channels, "slope_mv_per_sample", "0.00"))
                    + (middle ? "  ·  建议复测" : "");
                if (result.onset_sample > 0 && result.onset_sample <= samples.Count)
                {
                    int start = result.onset_sample - 1;
                    var marker = new StripLine
                    {
                        IntervalOffset = samples[start].Seconds,
                        BorderColor = Muted, BorderDashStyle = ChartDashStyle.Dash, BorderWidth = 2
                    };
                    chart.ChartAreas[0].AxisX.StripLines.Add(marker);
                    Series smooth = chart.Series[FilteredSeries];
                    for (int i = 0; i < result.filtered_ch0_mv.Length && start + i < samples.Count; i++)
                        smooth.Points.AddXY(samples[start + i].Seconds, result.filtered_ch0_mv[i]);
                }
                diagnostic.Text = middle ? "模型判定 · 正常（中间档，建议复测）" : "模型判定 · " + verdict.Text;
            }
            UpdateButtons();
        }

        private void UpdateButtons()
        {
            connect.Text = reader == null ? "连接串口" : "断开串口";
            connect.Enabled = !disconnecting;
            port.Enabled = reader == null;
            fruit.Enabled = captureStart == 0 && !evaluating;
            start.Enabled = ready && hasReading && !disconnecting && !evaluating && captureStart == 0;
            finish.Enabled = captureStart != 0;
        }

        private void ChangeFruit()
        {
            if (captureStart != 0 || evaluating) return;
            foreach (Series series in chart.Series) series.Points.Clear();
            chart.ChartAreas[0].AxisX.StripLines.Clear();
            verdict.Text = "等待检测";
            verdict.ForeColor = Blue;
            detail.Text = fruit.SelectedIndex == 1 ? "苹果模式 · 新鲜 / 疑似氧化" : "香蕉模式 · 新鲜 / 正常 / 疑似腐烂";
            prompt.Text = "空箱读数稳定后可以开始。";
            file.Text = "";
        }

        private static string FormatFeatures(DetectorResult result, int channels, string feature, string format)
        {
            var values = new string[channels];
            for (int i = 0; i < channels; i++)
                values[i] = result.features["ch" + i + "_" + feature].ToString(format, Invariant);
            return string.Join(" / ", values);
        }

        private void DrainUpdates()
        {
            Action update;
            for (int i = 0; i < 250 && updates.TryDequeue(out update); i++) update();
        }

        private static DataGridView MakeReadingsGrid()
        {
            var grid = new DataGridView
            {
                Dock = DockStyle.Fill, ReadOnly = true, AllowUserToAddRows = false, AllowUserToDeleteRows = false,
                AllowUserToResizeRows = false, RowHeadersVisible = false, MultiSelect = false,
                AutoSizeColumnsMode = DataGridViewAutoSizeColumnsMode.Fill,
                BackgroundColor = Color.White, SelectionMode = DataGridViewSelectionMode.FullRowSelect
            };
            grid.ColumnHeadersDefaultCellStyle.Alignment = DataGridViewContentAlignment.MiddleCenter;
            grid.DefaultCellStyle.Alignment = DataGridViewContentAlignment.MiddleCenter;
            grid.AlternatingRowsDefaultCellStyle.BackColor = Color.FromArgb(240, 246, 253);
            string[] headers = { "接收时间", "CH0 (mV)", "CH1 (mV)", "CH2 (mV)", "CH3 (mV)", "温度 (°C)", "相对湿度 (%)" };
            for (int i = 0; i < headers.Length; i++)
            {
                grid.Columns.Add("reading" + i, headers[i]);
                grid.Columns[i].SortMode = DataGridViewColumnSortMode.NotSortable;
            }
            return grid;
        }

        private static Button Button(string text)
        {
            return new Button { Text = text, Width = 110, Height = 33, Margin = new Padding(0, 1, 8, 0) };
        }

        private static Label Label(string text)
        {
            return new Label { Text = text, ForeColor = Ink, Dock = DockStyle.Fill, AutoEllipsis = true,
                TextAlign = ContentAlignment.MiddleLeft };
        }

        private static Label Heading(string text)
        {
            var label = Label(text);
            label.Font = new Font("Microsoft YaHei UI", 10f, FontStyle.Bold);
            return label;
        }

        private static TableLayoutPanel MakeLayout(params RowStyle[] rows)
        {
            var panel = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 1, RowCount = rows.Length };
            panel.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
            foreach (RowStyle row in rows) panel.RowStyles.Add(row);
            return panel;
        }

        private static FlowLayoutPanel Row(params Control[] controls)
        {
            var panel = new FlowLayoutPanel { Dock = DockStyle.Fill, WrapContents = false, Margin = new Padding(0) };
            panel.Controls.AddRange(controls);
            return panel;
        }

        private static Chart MakeChart()
        {
            var graph = new Chart { Dock = DockStyle.Fill, BackColor = Color.White, AntiAliasing = AntiAliasingStyles.All };
            ChartArea area = graph.ChartAreas.Add("Capture");
            area.AxisX.Title = "记录时间 (s)";
            area.AxisY.Title = "电压 (mV)";
            area.AxisX.Minimum = 0;
            area.AxisY.IsStartedFromZero = false;
            area.AxisX.MajorGrid.LineColor = area.AxisY.MajorGrid.LineColor = Color.FromArgb(226, 234, 243);
            Legend legend = graph.Legends.Add("Channels");
            legend.Docking = Docking.Top;
            legend.Alignment = StringAlignment.Center;
            var colors = new[] { Blue, Green, Color.FromArgb(151, 80, 139), Color.FromArgb(183, 111, 21) };
            for (int i = 0; i < colors.Length; i++)
            {
                Series series = graph.Series.Add("CH" + i);
                series.ChartType = SeriesChartType.Line;
                series.Color = colors[i];
                series.BorderWidth = 2;
            }
            Series filtered = graph.Series.Add(FilteredSeries);
            filtered.ChartType = SeriesChartType.Line;
            filtered.Color = Ink;
            filtered.BorderWidth = 2;
            filtered.BorderDashStyle = ChartDashStyle.Dash;
            return graph;
        }
    }

    internal static class BananaDetectorProgram
    {
        [STAThread]
        private static void Main()
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new DetectorForm());
        }
    }
}
