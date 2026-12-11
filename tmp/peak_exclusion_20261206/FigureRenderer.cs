using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Windows.Forms;
using System.Windows.Forms.DataVisualization.Charting;
using System.Web.Script.Serialization;

namespace ElectronicNose
{
    internal sealed class ReplayRow
    {
        public string[] values { get; set; }
        public double elapsed_s { get; set; }
        public uint mcu_ms { get; set; }
    }
    internal sealed class FigureData
    {
        public string source_name { get; set; }
        public string fruit { get; set; }
        public ReplayRow[] rows { get; set; }
        public DetectorResult prediction { get; set; }
        public double baseline_mv { get; set; }
        public double[] delta { get; set; }
        public double[] filtered { get; set; }
        public int onset_index { get; set; }
        public int analysis_index { get; set; }
        public int analysis_stop { get; set; }
        public int peak_index { get; set; }
        public double raw_peak_mv { get; set; }
        public double used_peak_mv { get; set; }
    }
    internal static class FigureRenderer
    {
        private static readonly CultureInfo Inv = CultureInfo.InvariantCulture;
        private static readonly BindingFlags Private = BindingFlags.Instance | BindingFlags.NonPublic;
        private static readonly Color Navy = Color.FromArgb(25, 48, 72);
        private static readonly Color Blue = Color.FromArgb(24, 97, 153);
        private static readonly Color Gray = Color.FromArgb(155, 165, 176);
        private static readonly string Root = Path.GetFullPath(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "..", ".."));
        private static readonly string Out = Path.Combine(Root, "output", "figures", "peak_exclusion_20261206");
        private static T Get<T>(DetectorForm form, string name)
        { return (T)typeof(DetectorForm).GetField(name, Private).GetValue(form); }
        private static void Set(DetectorForm form, string name, object value)
        { typeof(DetectorForm).GetField(name, Private).SetValue(form, value); }
        private static void Call(DetectorForm form, string name, params object[] values)
        { typeof(DetectorForm).GetMethod(name, Private).Invoke(form, values); }
        private static void Pump()
        { for (int i = 0; i < 5; i++) Application.DoEvents(); }
        private static StripLine Band(double from, double to)
        { return new StripLine { IntervalOffset = from, StripWidth = to - from, BackColor = Color.FromArgb(40, 224, 153, 55), BorderWidth = 0 }; }

        private static void WindowFigure(FigureData data)
        {
            using (var form = new DetectorForm())
            {
                form.StartPosition = FormStartPosition.Manual;
                form.Location = new Point(-20000, -20000);
                form.ShowInTaskbar = false;
                form.ClientSize = new Size(1500, 1050);
                form.Text = "Electronic Nose - Fruit Detector (Historical CSV Replay)";
                form.Show();
                Get<ComboBox>(form, "fruit").SelectedIndex = 0;
                Set(form, "captureFruit", data.fruit);
                Set(form, "samples", data.rows.Select(row => new DetectorReading(row.values, row.mcu_ms, row.elapsed_s)).ToList());
                var graphs = Get<Chart[]>(form, "charts");
                var grid = Get<DataGridView>(form, "readings");
                grid.Columns[0].HeaderText = "Time (s)";
                for (int i = 0; i < data.rows.Length; i++)
                {
                    ReplayRow row = data.rows[i];
                    for (int c = 0; c < 4; c++) graphs[c].Series[0].Points.AddXY(row.elapsed_s, double.Parse(row.values[c], Inv));
                    var cells = new object[7];
                    cells[0] = row.elapsed_s.ToString("0.0", Inv);
                    Array.Copy(row.values, 0, cells, 1, 6);
                    grid.Rows.Insert(0, cells);
                }
                foreach (Chart graph in graphs)
                {
                    graph.ChartAreas[0].AxisX.Maximum = Math.Ceiling(data.rows.Last().elapsed_s / 10) * 10;
                    graph.ChartAreas[0].AxisX.StripLines.Add(Band(data.rows[data.onset_index].elapsed_s, data.rows[data.analysis_index].elapsed_s));
                }
                Call(form, "ShowResult", Path.Combine(Root, "output", "banana_detection", data.source_name), data.prediction, null);
                foreach (Chart graph in graphs)
                {
                    if (graph.ChartAreas[0].AxisX.StripLines.Count != 3) throw new InvalidOperationException("Expected one band and two time markers.");
                    graph.ChartAreas[0].AxisX.StripLines[2].BorderDashStyle = ChartDashStyle.Dash;
                    graph.Titles[0].Text += " (" + graph.Name + ")";
                }
                ReplayRow last = data.rows.Last();
                string[] names = { "Alcohol", "Organic volatile gas", "Sulfides", "Acetone" };
                Get<Label>(form, "current").Text = string.Join("\n", Enumerable.Range(0, 4).Select(c => names[c] + "    " + last.values[c] + " mV"))
                    + "\nTemp " + last.values[4] + " °C  ·  RH " + last.values[5] + " %";
                Get<Label>(form, "serial").Text = "Historical CSV replay";
                Get<Label>(form, "prompt").Text = "Recording complete.\nDashed lines mark the skipped\ninitial transient (10 samples).";
                Get<Label>(form, "file").Text = "Source: " + data.source_name;
                Get<Label>(form, "diagnostic").Text = "Historical UART replay. Shaded interval is excluded from feature calculation; raw readings remain visible.";
                var note = new Label { Dock = DockStyle.Bottom, Height = 180,
                    Font = new Font("Segoe UI", 10f), ForeColor = Navy, Padding = new Padding(0, 12, 5, 0),
                    Text = string.Format(Inv,
                        "Initial transient skipped\nSamples {0}–{1}\n{2:0.0}–{3:0.0} s between dashed lines\n\nFeature analysis: samples {4}–{5}\nRaw Alcohol peak: +{6:0.0} mV\nSmoothed peak used: +{7:0.0} mV",
                        data.onset_index + 1, data.analysis_index, data.rows[data.onset_index].elapsed_s,
                        data.rows[data.analysis_index].elapsed_s, data.analysis_index + 1, data.analysis_stop,
                        data.raw_peak_mv, data.used_peak_mv) };
                Get<Label>(form, "current").Parent.Controls.Add(note);
                note.BringToFront();
                form.PerformLayout(); Pump(); Call(form, "FitDetailText"); Pump();
                if (Get<Label>(form, "verdict").Text != "Fresh") throw new InvalidOperationException("Unexpected historical result.");
                using (var image = new Bitmap(form.Width, form.Height))
                {
                    form.DrawToBitmap(image, new Rectangle(Point.Empty, form.Size));
                    image.Save(Path.Combine(Out, "01_detector_full_interface.png"), ImageFormat.Png);
                }
                form.Close();
            }
        }

        private static void CurveFigure(FigureData data)
        {
            using (var chart = new Chart())
            {
                chart.Size = new Size(2000, 1100);
                chart.BackColor = Color.White;
                chart.AntiAliasing = AntiAliasingStyles.All;
                chart.TextAntiAliasingQuality = TextAntiAliasingQuality.High;
                var area = chart.ChartAreas.Add("Response");
                area.Position = new ElementPosition(2, 12, 96, 76);
                area.InnerPlotPosition = new ElementPosition(9, 4, 88, 82);
                area.BackColor = Color.White;
                area.AxisX.Minimum = 0; area.AxisX.Maximum = 75; area.AxisX.Interval = 10;
                area.AxisX.Title = "UART record index";
                area.AxisY.Minimum = -10; area.AxisY.Maximum = 80; area.AxisY.Interval = 15;
                area.AxisY.Title = "Increase above baseline (mV)";
                foreach (Axis axis in new[] { area.AxisX, area.AxisY })
                {
                    axis.TitleFont = new Font("Segoe UI", 21f); axis.TitleForeColor = Navy;
                    axis.LabelStyle.Font = new Font("Segoe UI", 16f); axis.LabelStyle.ForeColor = Navy;
                    axis.LabelStyle.Format = "0"; axis.IsLabelAutoFit = false;
                    axis.LineColor = Color.FromArgb(190, 199, 208);
                    axis.MajorTickMark.LineColor = Color.FromArgb(190, 199, 208);
                    axis.MajorGrid.LineColor = Color.FromArgb(225, 230, 235);
                }
                area.AxisX.MajorGrid.Enabled = false;
                area.AxisY.StripLines.Add(new StripLine { IntervalOffset = 0, BorderColor = Color.FromArgb(160, 172, 186), BorderDashStyle = ChartDashStyle.Dot, BorderWidth = 1 });
                area.AxisX.StripLines.Add(Band(data.onset_index + 1, data.analysis_index + 1));
                foreach (double x in new[] { (double)data.onset_index + 1, (double)data.analysis_index + 1 })
                    area.AxisX.StripLines.Add(new StripLine { IntervalOffset = x, BorderColor = Color.FromArgb(106, 119, 135), BorderDashStyle = ChartDashStyle.Dash, BorderWidth = 3 });
                var raw = chart.Series.Add("Original UART readings");
                raw.ChartType = SeriesChartType.Line; raw.Color = Gray; raw.BorderWidth = 3;
                for (int i = 0; i < data.delta.Length; i++) raw.Points.AddXY(i + 1, data.delta[i]);
                var kept = chart.Series.Add("Smoothed analysis window");
                kept.ChartType = SeriesChartType.Line; kept.Color = Blue; kept.BorderWidth = 6;
                for (int i = 0; i < data.filtered.Length; i++) kept.Points.AddXY(data.analysis_index + 1 + i, data.filtered[i]);
                var peak = chart.Series.Add("Peak"); peak.ChartType = SeriesChartType.Point;
                peak.IsVisibleInLegend = false; peak.Color = Blue; peak.MarkerStyle = MarkerStyle.Circle; peak.MarkerSize = 13;
                peak.Points.AddXY(data.peak_index + 1, data.used_peak_mv);
                var title = chart.Titles.Add("Initial transient excluded from feature calculation");
                title.Font = new Font("Segoe UI", 23f, FontStyle.Bold); title.ForeColor = Navy;
                title.Position = new ElementPosition(6, 1, 91, 5);
                var subtitle = chart.Titles.Add(string.Format(Inv, "Banana record   Alcohol (CH0)   Baseline {0:0.0} mV", data.baseline_mv));
                subtitle.Font = new Font("Segoe UI", 15f); subtitle.ForeColor = Color.FromArgb(90, 105, 122);
                subtitle.Position = new ElementPosition(6, 6, 91, 4);
                var legend = chart.Legends.Add("Legend"); legend.Font = new Font("Segoe UI", 15f); legend.ForeColor = Navy;
                legend.Position = new ElementPosition(34, 89, 61, 6); legend.LegendStyle = LegendStyle.Row;
                chart.Annotations.Add(new TextAnnotation { Text = "Skipped\ninitial transient", Font = new Font("Segoe UI", 14f, FontStyle.Bold),
                    ForeColor = Color.FromArgb(138, 92, 32), AxisX = area.AxisX, AxisY = area.AxisY,
                    AnchorX = (data.onset_index + data.analysis_index + 2) / 2.0, AnchorY = 78,
                    AnchorAlignment = ContentAlignment.TopCenter, IsSizeAlwaysRelative = true, Width = 17, Height = 10, BackColor = Color.Transparent });
                chart.Annotations.Add(new TextAnnotation { Text = string.Format(Inv, "Peak used: +{0:0.0} mV", data.used_peak_mv),
                    Font = new Font("Segoe UI", 16f, FontStyle.Bold), ForeColor = Blue, AxisX = area.AxisX, AxisY = area.AxisY,
                    AnchorX = 35, AnchorY = 51, AnchorAlignment = ContentAlignment.MiddleCenter, IsSizeAlwaysRelative = true, Width = 29, Height = 7 });
                var footer = chart.Titles.Add(string.Format(Inv, "Dashed lines: records {0} and {1}. Analysis: records {1}–{2}. Source: {3}",
                    data.onset_index + 1, data.analysis_index + 1, data.analysis_stop, data.source_name));
                footer.Font = new Font("Segoe UI", 11f); footer.ForeColor = Color.FromArgb(90, 105, 122);
                footer.Position = new ElementPosition(4, 96, 92, 3);
                chart.SaveImage(Path.Combine(Out, "02_increase_above_baseline.png"), ChartImageFormat.Png);
            }
        }
        [STAThread]
        private static int Main()
        {
            try
            {
                EnglishUi.Initialize(); Application.EnableVisualStyles(); Application.SetCompatibleTextRenderingDefault(false);
                var data = new JavaScriptSerializer().Deserialize<FigureData>(File.ReadAllText(Path.Combine(Out, "figure_data.json")));
                WindowFigure(data); CurveFigure(data);
                Console.WriteLine("Rendered two historical-data figures without a serial connection.");
                return 0;
            }
            catch (Exception error) { Console.Error.WriteLine(error); return 1; }
        }
    }
}
