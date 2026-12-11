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
        private static readonly string[] GasNames = { "Alcohol", "Organic volatile gas", "Sulfides", "Acetone" };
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
        private readonly Button connect = Button("Connect");
        private readonly Button start = Button("Start");
        private readonly Button finish = Button("Finish and Classify");
        private readonly Label serial = Label("Not connected");
        private readonly Label prompt = Label("Connect and receive sensor data to begin.");
        private readonly Label current = Label("Waiting for readings");
        private readonly Label verdict = Label("Ready to Detect");
        private readonly Label detail = Label("Results appear after you finish the recording.");
        private readonly Label file = Label("");
        private readonly Chart[] charts = MakeCharts();
        private readonly DataGridView readings = MakeReadingsGrid();
        private readonly Label diagnostic = Label("The readings table updates continuously while connected.");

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
            get { return fruit.SelectedIndex == 2 ? "pear" : fruit.SelectedIndex == 1 ? "apple" : "banana"; }
        }

        internal DetectorForm()
        {
            Text = "Electronic Nose - Fruit Detector";
            Font = new Font("Segoe UI", 10f);
            StartPosition = FormStartPosition.CenterScreen;
            AutoScaleMode = AutoScaleMode.Dpi;
            ClientSize = new Size(1180, 850);
            MinimumSize = new Size(980, 760);
            BackColor = Color.FromArgb(238, 244, 250);

            var page = MakeLayout(new RowStyle(SizeType.Absolute, 50), new RowStyle(SizeType.Absolute, 44),
                new RowStyle(SizeType.Percent, 74), new RowStyle(SizeType.Absolute, 30),
                new RowStyle(SizeType.Percent, 26), new RowStyle(SizeType.Absolute, 25));
            page.Padding = new Padding(16, 10, 16, 14);
            var title = Label("Fruit Condition Detector");
            title.Font = new Font(Font.FontFamily, 21f, FontStyle.Bold);
            page.Controls.Add(title, 0, 0);
            fruit.Items.AddRange(new object[] { "Banana", "Apple", "Pear" });
            fruit.SelectedIndex = 0;
            page.Controls.Add(Row(new Label { Text = "Port", AutoSize = true, Margin = new Padding(0, 8, 8, 0) },
                port, connect, new Label { Text = "115200 · 8N1", AutoSize = true, Margin = new Padding(5, 8, 8, 0) },
                new Label { Text = "Fruit", AutoSize = true, Margin = new Padding(0, 8, 6, 0) }, fruit, serial), 0, 1);
            port.Margin = new Padding(0, 5, 9, 0);
            serial.AutoSize = true;
            serial.Margin = new Padding(8, 8, 0, 0);
            serial.ForeColor = Muted;

            var body = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 2, RowCount = 1, Margin = new Padding(0) };
            body.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 33));
            body.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 67));
            var action = MakeLayout(new RowStyle(SizeType.Absolute, 31), new RowStyle(SizeType.Absolute, 42),
                new RowStyle(SizeType.Absolute, 74), new RowStyle(SizeType.Absolute, 26), new RowStyle(SizeType.Percent, 100));
            action.Margin = new Padding(0, 0, 12, 0);
            action.Padding = new Padding(13, 7, 13, 9);
            action.BackColor = Color.White;
            start.Width = 75;
            finish.Width = 140;
            action.Controls.Add(Heading("Current Recording"), 0, 0);
            action.Controls.Add(Row(start, finish), 0, 1);
            action.Controls.Add(prompt, 0, 2);
            action.Controls.Add(Heading("Latest Valid Readings"), 0, 3);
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
            detail.AutoEllipsis = false;
            result.Controls.Add(verdict, 0, 0);
            result.Controls.Add(detail, 0, 1);
            result.Controls.Add(MakeChartGrid(charts), 0, 2);
            result.Controls.Add(file, 0, 3);
            body.Controls.Add(result, 1, 0);
            page.Controls.Add(body, 0, 2);
            page.Controls.Add(Heading("Live UART Readings · Newest First"), 0, 3);
            page.Controls.Add(readings, 0, 4);
            diagnostic.ForeColor = Muted;
            page.Controls.Add(diagnostic, 0, 5);
            Controls.Add(page);
            detail.TextChanged += delegate { FitDetailText(); };
            detail.SizeChanged += delegate
            {
                if (IsHandleCreated && !IsDisposed && !Disposing)
                    BeginInvoke((Action)FitDetailText);
            };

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
                current.Text = "Waiting for readings";
                readings.Rows.Clear();
                serial.Text = "Opening serial port";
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
                            if (captureStart != 0) CancelCapture();
                            if (ready || disconnecting) serial.Text = "Port disconnected";
                            diagnostic.Text = disconnecting || exitCode == 0 ? "Serial port disconnected."
                                : "Serial reader stopped. Exit code: " + exitCode + ". " + diagnostic.Text;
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
                serial.Text = "Connection failed";
                diagnostic.Text = error.Message;
            }
            UpdateButtons();
        }

        private void Disconnect()
        {
            if (captureStart != 0) CancelCapture();
            disconnecting = true;
            serial.Text = "Disconnecting";
            Detection.Stop(reader);
            UpdateButtons();
        }

        private void Diagnose(string line)
        {
            if (disconnecting) return;
            if (line.StartsWith("Opened ", StringComparison.Ordinal))
            {
                ready = true;
                serial.Text = "Port open, waiting for data";
                diagnostic.Text = line;
            }
            else if (line.StartsWith("Cannot open ", StringComparison.Ordinal))
            {
                serial.Text = "Port unavailable; check connection";
                diagnostic.Text = line;
            }
            else if (line.StartsWith("Waiting:", StringComparison.Ordinal))
            {
                serial.Text = "Waiting for UART data";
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
            serial.Text = "Connected, receiving data";
            var currentLines = new string[VoltageChannels + 1];
            for (int channel = 0; channel < VoltageChannels; channel++)
                currentLines[channel] = GasNames[channel] + "    " + values[channel] + " mV";
            currentLines[VoltageChannels] = string.Format("Temp {0} °C  ·  RH {1} %", values[4], values[5]);
            current.Text = string.Join("\n", currentLines);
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
                double timeMaximum = Math.Max(10, Math.Ceiling(seconds / 10) * 10);
                for (int channel = 0; channel < VoltageChannels; channel++)
                {
                    charts[channel].Series[0].Points.AddXY(seconds, int.Parse(values[channel], Invariant));
                    charts[channel].ChartAreas[0].AxisX.Maximum = timeMaximum;
                }
                string instruction = samples.Count < 10 ? "Keep the chamber empty for the baseline."
                    : samples.Count < 70 ? "Insert the fruit, then record for about 60 seconds."
                    : "Ready: click Finish and Classify.";
                prompt.Text = instruction + "\nSamples: " + samples.Count + " · " + seconds.ToString("0", Invariant) + " s";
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
            ClearCharts();
            verdict.ForeColor = Blue;
            verdict.Text = "Recording";
            detail.Text = "The model runs when you finish recording.";
            file.Text = "";
            prompt.Text = "Keep the chamber empty for the baseline.";
            diagnostic.Text = "Recording started.";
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
            diagnostic.Text = "Recording finished. Valid samples: " + completed.Count + ".";
            if (completed.Count == 0)
            {
                ShowResult(null, null, "No valid data was received during this recording.");
                return;
            }
            evaluating = true;
            verdict.Text = "Classifying…";
            prompt.Text = "Saving the recording and running the model.";
            UpdateButtons();
            Task.Run(delegate
            {
                string saved = null;
                DetectorResult prediction = null;
                string failure = null;
                try
                {
                    saved = Detection.SaveForFruit(completed, completedFruit);
                    if (timingError) failure = "A long UART interruption or MCU restart occurred. Please retest.";
                    else prediction = Detection.Predict(saved, completedFruit);
                }
                catch (Exception error) { failure = error.Message; }
                updates.Enqueue(delegate { ShowResult(saved, prediction, failure); });
            });
        }

        private void CancelCapture()
        {
            captureStart = 0;
            ShowResult(null, null, "The serial connection was lost during recording. Reconnect and retest.");
        }

        private void ShowResult(string path, DetectorResult result, string failure)
        {
            evaluating = false;
            prompt.Text = "Finished. Remove the fruit and wait for stable empty-chamber readings.";
            file.Text = path == null ? "" : "Saved to output/" + captureFruit + "_detection · " + Path.GetFileName(path);
            if (result == null)
            {
                verdict.Text = "Unable to Classify";
                verdict.ForeColor = Red;
                detail.Text = failure;
                diagnostic.Text = "Unable to classify · " + failure;
            }
            else
            {
                bool suspect = result.grade == "suspect_rotten";
                bool oxidized = result.grade == "oxidized";
                bool middle = result.grade == "normal" || result.grade == "uncertain";
                verdict.Text = suspect ? "Suspected Spoilage" : oxidized ? "Suspected Oxidation" : middle ? "Normal" : "Fresh";
                verdict.ForeColor = suspect ? Red : (middle || oxidized) ? Amber : Green;
                bool pear = result.fruit == "pear";
                bool apple = result.fruit == "apple";
                int channels = apple || pear ? 4 : 3;
                string modelLabel = pear ? "Pear · 4 channels (trial)" : apple ? "Apple · 4 channels"
                    : result.variant == "multichannel" ? "Banana · 3 channels" : "Banana · " + GasNames[0];
                if (result.analysis_start_sample > result.onset_sample)
                    modelLabel += " · Skipped first " + (result.analysis_start_sample - result.onset_sample) + " points";
                detail.Text = string.Format(Invariant,
                    (pear ? "Reference score" : "Score") + " {0:0.000}  ·  {1}\nSmoothed peaks (mV): {2}\nRaw slopes (mV/sample): {3}",
                    result.score, modelLabel,
                    FormatFeatures(result, channels, "filtered_peak_mv", "0.0"),
                    FormatFeatures(result, channels, "slope_mv_per_sample", "0.00"))
                    + (middle ? "  ·  Please retest" : "");
                if (result.onset_sample > 0 && result.onset_sample <= samples.Count)
                {
                    AddTimeMarker(samples[result.onset_sample - 1].Seconds, Muted, ChartDashStyle.Dash);
                    if (result.analysis_start_sample > result.onset_sample && result.analysis_start_sample <= samples.Count)
                        AddTimeMarker(samples[result.analysis_start_sample - 1].Seconds, Blue, ChartDashStyle.DashDot);
                }
                diagnostic.Text = middle ? "Model result · Normal (intermediate range; please retest)" : "Model result · " + verdict.Text;
            }
            UpdateButtons();
        }

        private void UpdateButtons()
        {
            connect.Text = reader == null ? "Connect" : "Disconnect";
            connect.Enabled = !disconnecting;
            port.Enabled = reader == null;
            fruit.Enabled = captureStart == 0 && !evaluating;
            start.Enabled = ready && hasReading && !disconnecting && !evaluating && captureStart == 0;
            finish.Enabled = captureStart != 0;
        }

        private void ChangeFruit()
        {
            if (captureStart != 0 || evaluating) return;
            ClearCharts();
            verdict.Text = "Ready to Detect";
            verdict.ForeColor = Blue;
            detail.Text = fruit.SelectedIndex == 2 ? "Pear trial mode · Fresh / Suspected Oxidation\nBased on one recording per class."
                : fruit.SelectedIndex == 1 ? "Apple mode · Fresh / Suspected Oxidation" : "Banana mode · Fresh / Normal / Suspected Spoilage";
            prompt.Text = "Start when the empty-chamber readings are stable.";
            file.Text = "";
        }

        private void FitDetailText()
        {
            if (IsDisposed || Disposing) return;
            var panel = detail.Parent as TableLayoutPanel;
            if (panel == null || detail.Width <= 0) return;
            int rowIndex = panel.GetRow(detail);
            if (rowIndex < 0 || rowIndex >= panel.RowStyles.Count) return;
            int height = TextRenderer.MeasureText(detail.Text, detail.Font,
                new Size(detail.Width, int.MaxValue),
                TextFormatFlags.WordBreak | TextFormatFlags.TextBoxControl | TextFormatFlags.NoPadding).Height;
            RowStyle row = panel.RowStyles[rowIndex];
            int desired = Math.Max(62, height + 6);
            if (row.Height != desired) row.Height = desired;
            panel.PerformLayout();
        }

        private static string FormatFeatures(DetectorResult result, int channels, string feature, string format)
        {
            var values = new string[channels];
            for (int i = 0; i < channels; i++)
                values[i] = GasNames[i] + " " + result.features["ch" + i + "_" + feature].ToString(format, Invariant);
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
            grid.ColumnHeadersHeightSizeMode = DataGridViewColumnHeadersHeightSizeMode.AutoSize;
            grid.DefaultCellStyle.Alignment = DataGridViewContentAlignment.MiddleCenter;
            grid.AlternatingRowsDefaultCellStyle.BackColor = Color.FromArgb(240, 246, 253);
            string[] headers = { "Time", GasNames[0] + " (mV)", GasNames[1] + " (mV)", GasNames[2] + " (mV)", GasNames[3] + " (mV)", "Temp (°C)", "Humidity (%RH)" };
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
            label.Font = new Font("Segoe UI", 10f, FontStyle.Bold);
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

        private void ClearCharts()
        {
            foreach (Chart graph in charts)
            {
                graph.Series[0].Points.Clear();
                graph.ChartAreas[0].AxisX.StripLines.Clear();
                graph.ChartAreas[0].AxisX.Maximum = 10;
            }
        }

        private void AddTimeMarker(double seconds, Color color, ChartDashStyle style)
        {
            foreach (Chart graph in charts)
                graph.ChartAreas[0].AxisX.StripLines.Add(new StripLine
                {
                    IntervalOffset = seconds, BorderColor = color, BorderDashStyle = style, BorderWidth = 2
                });
        }

        private static Chart[] MakeCharts()
        {
            var graphs = new Chart[VoltageChannels];
            for (int channel = 0; channel < graphs.Length; channel++) graphs[channel] = MakeChart(channel);
            return graphs;
        }

        private static TableLayoutPanel MakeChartGrid(Chart[] graphs)
        {
            var grid = new TableLayoutPanel
            {
                Dock = DockStyle.Fill, ColumnCount = 2, RowCount = 2, Margin = new Padding(0)
            };
            for (int i = 0; i < 2; i++)
            {
                grid.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 50));
                grid.RowStyles.Add(new RowStyle(SizeType.Percent, 50));
            }
            for (int channel = 0; channel < graphs.Length; channel++)
                grid.Controls.Add(graphs[channel], channel % 2, channel / 2);
            return grid;
        }

        private static Chart MakeChart(int channel)
        {
            var colors = new[] { Blue, Green, Color.FromArgb(151, 80, 139), Color.FromArgb(183, 111, 21) };
            var graph = new Chart
            {
                Name = "CH" + channel, Dock = DockStyle.Fill, BackColor = Color.White,
                AntiAliasing = AntiAliasingStyles.All, Margin = new Padding(2, 2, 4, 4)
            };
            Title title = graph.Titles.Add(GasNames[channel]);
            title.Font = new Font("Segoe UI", 10f, FontStyle.Bold);
            title.ForeColor = colors[channel];
            ChartArea area = graph.ChartAreas.Add("Capture");
            area.AxisX.Title = "Time (s)";
            area.AxisY.Title = "mV";
            area.AxisX.TitleFont = area.AxisY.TitleFont = new Font("Segoe UI", 8f);
            area.AxisX.LabelStyle.Font = area.AxisY.LabelStyle.Font = new Font("Segoe UI", 8f);
            area.AxisY.IntervalAutoMode = IntervalAutoMode.VariableCount;
            area.AxisY.IsLabelAutoFit = false;
            area.AxisX.Minimum = 0;
            area.AxisX.Maximum = 10;
            area.AxisY.IsStartedFromZero = false;
            area.AxisX.MajorGrid.LineColor = area.AxisY.MajorGrid.LineColor = Color.FromArgb(226, 234, 243);
            Series series = graph.Series.Add(GasNames[channel]);
            series.ChartType = SeriesChartType.Line;
            series.Color = colors[channel];
            series.BorderWidth = 2;
            series.IsVisibleInLegend = false;
            return graph;
        }
    }

    internal static class BananaDetectorProgram
    {
        [STAThread]
        private static void Main()
        {
            EnglishUi.Initialize();
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new DetectorForm());
        }
    }
}
