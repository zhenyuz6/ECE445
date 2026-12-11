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
    internal static class PearVerification
    {
        private static readonly BindingFlags Fields = BindingFlags.Instance | BindingFlags.NonPublic;
        private static readonly string Workspace = Path.GetFullPath(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "..", ".."));
        private static readonly string Review = Path.Combine(Workspace, "tmp", "pear_ui_review");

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

        private static void Verify(string folder, string expected)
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
                    selector.SelectedIndex = 2;
                    Check((string)typeof(DetectorForm).GetProperty("SelectedFruit", Fields).GetValue(form, null) == "pear", "Incorrect fruit mapping.");
                    if (folder == "新鲜梨_1") Picture(form, "pear_idle");
                    string[][] rows = File.ReadLines(Path.Combine(Workspace, "output", "pear_training", folder, "1.csv"))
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
                    Chart graph = Get<Chart>(form, "chart");
                    for (int channel = 0; channel < 4; channel++)
                        Check(graph.Series[channel].Points.Count == rows.Length, "A channel is missing from the chart.");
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
                    Check(Regex.IsMatch(name, @"^pear_[0-9_]+[a-f0-9]{8}\.csv$"), "Incorrect pear output name: " + fileLabel);
                    saved = Path.Combine(Workspace, "output", "pear_detection", name);
                    string verdict = Get<Label>(form, "verdict").Text;
                    Check(verdict == expected, "Incorrect result: " + verdict + " | " + Get<Label>(form, "detail").Text);
                    string detail = Get<Label>(form, "detail").Text;
                    Check(detail.Contains("CH0–3") && detail.Contains("(trial)") && detail.StartsWith("Reference score"), "Missing pear result metadata.");
                    Check(selector.Enabled, "Fruit selector remains locked after classification.");
                    Check(File.ReadAllLines(saved).Length == rows.Length + 1, "Saved CSV row count differs.");
                    Check(File.ReadLines(saved).First() == CaptureData.Header + ",elapsed_s,mcu_ms", "Incorrect CSV header.");
                    Check(graph.Series["CH0 Smoothed"].Points.Count == 30, "Missing filtered response curve.");
                    Picture(form, folder + "_result");
                    form.Size = form.MinimumSize;
                    Picture(form, folder + "_minimum");
                    Console.WriteLine("{0}: {1}; {2} rows; four curves, CSV save and Python inference passed.", folder, verdict, rows.Length);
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
                Verify("新鲜梨_1", "Fresh");
                Verify("氧化梨_1", "Suspected Oxidation");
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
