using System;
using System.Diagnostics;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows.Forms;
using System.Windows.Forms.DataVisualization.Charting;

namespace ElectronicNose
{
    internal static class AppleReferenceVerification
    {
        private static readonly BindingFlags Fields = BindingFlags.Instance | BindingFlags.NonPublic;
        private static readonly string Workspace = Path.GetFullPath(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "..", ".."));
        private static readonly string Review = Path.Combine(Workspace, "tmp", "apple_normal_reference_review");

        private static T Get<T>(DetectorForm form, string name)
        {
            return (T)typeof(DetectorForm).GetField(name, Fields).GetValue(form);
        }

        private static void Call(DetectorForm form, string name, params object[] arguments)
        {
            typeof(DetectorForm).GetMethod(name, Fields).Invoke(form, arguments);
        }

        private static void Check(bool condition, string message)
        {
            if (!condition) throw new InvalidOperationException(message);
        }

        private static void Picture(Form form, string name)
        {
            form.PerformLayout();
            Application.DoEvents();
            using (var bitmap = new Bitmap(form.Width, form.Height))
            {
                form.DrawToBitmap(bitmap, new Rectangle(Point.Empty, form.Size));
                bitmap.Save(Path.Combine(Review, name + ".png"));
            }
        }

        private static void Verify(string fruit, int fruitIndex, string folder, string expected)
        {
            string saved = null;
            using (var form = new DetectorForm())
            {
                try
                {
                    form.StartPosition = FormStartPosition.Manual;
                    form.Location = new Point(-20000, -20000);
                    form.ShowInTaskbar = false;
                    form.Show();
                    var selector = Get<ComboBox>(form, "fruit");
                    Check(string.Join(",", selector.Items.Cast<string>()) == "Banana,Apple,Pear", "Missing fruit option.");
                    selector.SelectedIndex = fruitIndex;
                    Check((string)typeof(DetectorForm).GetProperty("SelectedFruit", Fields).GetValue(form, null) == fruit, "Incorrect fruit mapping.");
                    if (folder == "新鲜梨_1") Picture(form, "four_charts_idle");
                    string[][] rows = File.ReadLines(Path.Combine(Workspace, "output", fruit + "_training", folder, "1.csv"))
                        .Skip(1).Where(line => line.Length > 0).Select(line => line.Split(',')).ToArray();
                    Call(form, "Receive", "1000,1200,1000,2000,1900,967,806,1612,1531,3300,2500,4500,1,1,1,0,0", Stopwatch.GetTimestamp());
                    Call(form, "StartCapture");
                    Check(!selector.Enabled, "Fruit selector unlocked during recording.");
                    long start = Stopwatch.GetTimestamp() - (rows.Length + 2L) * Stopwatch.Frequency;
                    typeof(DetectorForm).GetField("captureStart", Fields).SetValue(form, start);
                    for (int i = 0; i < rows.Length; i++)
                    {
                        string[] row = rows[i];
                        int raw3 = (int)Math.Round(int.Parse(row[3], CultureInfo.InvariantCulture) * 4095.0 / 3300);
                        int temperature = (int)Math.Round(double.Parse(row[4], CultureInfo.InvariantCulture) * 100);
                        int humidity = (int)Math.Round(double.Parse(row[5], CultureInfo.InvariantCulture) * 100);
                        string packet = string.Format(CultureInfo.InvariantCulture,
                            "{0},1200,1000,2000,{1},{2},{3},{4},{5},3300,{6},{7},1,1,1,0,0",
                            1000 * (i + 2), raw3, row[0], row[1], row[2], row[3], temperature, humidity);
                        Call(form, "Receive", packet, start + i * Stopwatch.Frequency);
                    }
                    Chart[] graphs = Get<Chart[]>(form, "charts");
                    for (int channel = 0; channel < 4; channel++)
                        {
                        Check(graphs[channel].Series.Count == 1, "Extra series remains in a chart.");
                        Check(graphs[channel].Series[0].Name == new[] { "Alcohol", "Air Quality", "Sulfides", "Acetone" }[channel], "Incorrect gas series label.");
                        string gas = new[] { "Alcohol", "Air Quality", "Sulfides", "Acetone" }[channel];
                        Check(graphs[channel].Titles[0].Text == gas, "Incorrect gas chart title.");
                        Check(Get<DataGridView>(form, "readings").Columns[channel + 1].HeaderText == gas + " (mV)", "Incorrect gas table header.");
                        Check(Get<Label>(form, "current").Text.Contains(gas), "A gas label is missing from the latest readings.");
                        Check(graphs[channel].Series[0].Points.Count == rows.Length, "A channel is missing from the chart.");
                        Check(graphs[channel].ChartAreas[0].AxisX.Maximum == graphs[0].ChartAreas[0].AxisX.Maximum, "Time axes differ.");
                        Check(!graphs[channel].ChartAreas[0].AxisY.IsStartedFromZero, "Voltage axes must scale independently.");
                    }
                    Picture(form, fruit + "_recording");
                    Call(form, "FinishCapture");
                    var wait = Stopwatch.StartNew();
                    while (Get<bool>(form, "evaluating") && wait.ElapsedMilliseconds < 20000)
                    {
                        Application.DoEvents();
                        Thread.Sleep(40);
                    }
                    Check(!Get<bool>(form, "evaluating"), "Classification timed out.");
                    string fileLabel = Get<Label>(form, "file").Text;
                    string name = fileLabel.Split(new[] { " · " }, StringSplitOptions.None).Last();
                    Check(Regex.IsMatch(name, "^" + fruit + @"_[0-9_]+[a-f0-9]{8}\.csv$"), "Incorrect pear output name: " + fileLabel);
                    saved = Path.Combine(Workspace, "output", fruit + "_detection", name);
                    string verdict = Get<Label>(form, "verdict").Text;
                    Check(verdict == expected, "Incorrect result: " + verdict + " | " + Get<Label>(form, "detail").Text);
                    string detail = Get<Label>(form, "detail").Text;
                    Check(detail.Contains("Alcohol ") && detail.Contains("Air Quality ") && detail.Contains("Sulfides "), "Missing gas names in result features.");
                    Check(!detail.Contains("CH0") && !detail.Contains("CH1") && !detail.Contains("CH2") && !detail.Contains("CH3"), "Old channel names remain in the result.");
                    if (fruit != "banana") Check(detail.Contains("Acetone "), "Missing acetone result feature.");
                    Check(selector.Enabled, "Fruit selector remains locked after classification.");
                    Check(File.ReadAllLines(saved).Length == rows.Length + 1, "Saved CSV row count differs.");
                    Check(File.ReadLines(saved).First() == CaptureData.Header + ",elapsed_s,mcu_ms", "Incorrect CSV header.");
                    foreach (Chart graph in graphs)
                    {
                        Check(graph.Series.Count == 1 && graph.Series[0].Points.Count == rows.Length, "A chart changed raw readings after classification.");
                        Check(graph.ChartAreas[0].AxisX.StripLines.Count == (fruit == "pear" ? 1 : 2), "Response marker is missing.");
                    }
                    Picture(form, folder + "_result");
                    form.Size = form.MinimumSize;
                    Picture(form, folder + "_minimum");
                    Console.WriteLine("{0}: {1}; {2} rows; four separate plots, CSV save and model inference passed.", folder, verdict, rows.Length);
                    selector.SelectedIndex = (fruitIndex + 1) % 3;
                    foreach (Chart graph in graphs)
                    {
                        Check(graph.Series[0].Points.Count == 0, "Fruit switch did not clear every chart.");
                        Check(graph.ChartAreas[0].AxisX.StripLines.Count == 0, "Fruit switch left a response marker.");
                        Check(graph.ChartAreas[0].AxisX.Maximum == 10, "Fruit switch did not reset the time axis.");
                    }
                }
                finally
                {
                    form.Close();
                    if (saved != null && File.Exists(saved)) File.Delete(saved);
                }
            }
        }

        [STAThread]
        private static int Main()
        {
            try
            {
                EnglishUi.Initialize();
                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);
                Directory.CreateDirectory(Review);
                Verify("pear", 2, "新鲜梨_1", "Fresh");
                Verify("pear", 2, "氧化梨_1", "Suspected Oxidation");
                Verify("apple", 1, "新鲜苹果_1", "Fresh");
                Verify("apple", 1, "正常苹果_20261202", "Fresh");
                string bananaFile = Path.Combine(Workspace, "output", "banana_training", "新鲜香蕉_1", "1.csv");
                string bananaGrade = Detection.Predict(bananaFile, "banana").grade;
                string bananaExpected = bananaGrade == "fresh" ? "Fresh" : bananaGrade == "normal" ? "Normal" : "Suspected Spoilage";
                Verify("banana", 0, "新鲜香蕉_1", bananaExpected);
                return 0;
            }
            catch (Exception error)
            {
                Console.Error.WriteLine(error);
                return 1;
            }
        }
    }
}
