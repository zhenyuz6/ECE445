using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Text;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;

namespace ElectronicNose
{
    internal sealed class DetectorReading
    {
        internal readonly string[] Values;
        internal readonly uint McuMs;
        internal readonly double Seconds;

        internal DetectorReading(string[] values, uint mcuMs, double seconds)
        {
            Values = values;
            McuMs = mcuMs;
            Seconds = seconds;
        }
    }

    internal sealed class DetectorResult
    {
        public string grade { get; set; }
        public string fruit { get; set; }
        public string variant { get; set; }
        public double score { get; set; }
        public int onset_sample { get; set; }
        public double[] filtered_ch0_mv { get; set; }
        public int[] outlier_samples { get; set; }
        public Dictionary<string, double> features { get; set; }
    }

    internal static class Detection
    {
        private static readonly CultureInfo Invariant = CultureInfo.InvariantCulture;
        private static readonly string Workspace = Path.GetFullPath(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "..", ".."));

        internal static Process CreateReader(string port)
        {
            if (!Regex.IsMatch(port, @"^COM[1-9][0-9]*$", RegexOptions.CultureInvariant))
                throw new ArgumentException("请输入 COM3 这样的串口名称。");
            string reader = Path.Combine(Workspace, "tools", "uart_reader", "uart_reader.exe");
            if (!File.Exists(reader)) throw new FileNotFoundException("找不到串口读取器。", reader);
            return new Process { StartInfo = Redirected(reader, "--port " + port + " --baud 115200 --raw") };
        }

        internal static string Save(IList<DetectorReading> samples, string directory, string fruit = "banana")
        {
            Directory.CreateDirectory(directory);
            string name = fruit + "_" + DateTime.Now.ToString("yyyyMMdd_HHmmss", Invariant)
                + "_" + Guid.NewGuid().ToString("N").Substring(0, 8) + ".csv";
            string target = Path.Combine(directory, name);
            string partial = target + ".tmp";
            try
            {
                using (var file = new FileStream(partial, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                using (var writer = new StreamWriter(file, new UTF8Encoding(false)))
                {
                    writer.WriteLine(CaptureData.Header + ",elapsed_s,mcu_ms");
                    foreach (DetectorReading sample in samples)
                        writer.WriteLine("{0},{1},{2}", string.Join(",", sample.Values),
                            sample.Seconds.ToString("0.000", Invariant), sample.McuMs.ToString(Invariant));
                }
                File.Move(partial, target);
                return target;
            }
            finally
            {
                if (File.Exists(partial)) File.Delete(partial);
            }
        }

        internal static string Save(IList<DetectorReading> samples)
        {
            return Save(samples, Path.Combine(Workspace, "output", "banana_detection"));
        }

        internal static string SaveForFruit(IList<DetectorReading> samples, string fruit)
        {
            if (fruit != "banana" && fruit != "apple") throw new ArgumentException("无法识别水果种类。");
            return Save(samples, Path.Combine(Workspace, "output", fruit + "_detection"), fruit);
        }

        internal static DetectorResult Predict(string csvPath, string fruit = "banana")
        {
            if (fruit != "banana" && fruit != "apple") throw new ArgumentException("无法识别水果种类。");
            string script = Path.Combine(Workspace, "tools", "banana_classifier", "banana_classifier.py");
            string profile = Environment.GetEnvironmentVariable("USERPROFILE")
                ?? Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
            string python = Path.Combine(profile,
                ".cache", "codex-runtimes", "codex-primary-runtime", "dependencies", "python", "python.exe");
            string args = "\"" + script + "\" \"" + csvPath + "\" --fruit " + fruit;
            if (!File.Exists(python))
            {
                python = "py.exe";
                args = "-3 " + args;
            }
            var info = Redirected(python, args);
            info.StandardOutputEncoding = Encoding.UTF8;
            info.StandardErrorEncoding = Encoding.UTF8;
            info.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
            using (Process process = Process.Start(info))
            {
                var output = process.StandardOutput.ReadToEndAsync();
                var errors = process.StandardError.ReadToEndAsync();
                if (!process.WaitForExit(15000))
                {
                    Stop(process);
                    throw new TimeoutException("分类器运行超时。");
                }
                if (process.ExitCode != 0)
                {
                    string detail = errors.GetAwaiter().GetResult().Trim();
                    if (detail.Contains("no sustained sensor rise"))
                        detail = "没有检测到持续上升，请确认水果已放入后再试。";
                    else if (detail.Contains("readings are required"))
                        detail = "有效数据不足。先录约 10 秒空箱，放入水果后继续录约 60 秒。";
                    throw new InvalidDataException(detail.Length > 0 ? detail : "分类器没有返回结果。");
                }
                var result = new JavaScriptSerializer().Deserialize<DetectorResult>(output.GetAwaiter().GetResult());
                string[] grades = fruit == "apple" ? new[] { "fresh", "oxidized", "uncertain" }
                    : new[] { "fresh", "normal", "suspect_rotten" };
                if (result == null || result.fruit != fruit || Array.IndexOf(grades, result.grade) < 0 ||
                    result.filtered_ch0_mv == null || result.outlier_samples == null || result.features == null)
                    throw new InvalidDataException("分类器返回了无法识别的结果。");
                return result;
            }
        }

        internal static void Stop(Process process)
        {
            try { if (!process.HasExited) process.Kill(); }
            catch (InvalidOperationException) { }
            catch (System.ComponentModel.Win32Exception) { if (!process.HasExited) throw; }
        }

        private static ProcessStartInfo Redirected(string executable, string arguments)
        {
            return new ProcessStartInfo
            {
                FileName = executable, Arguments = arguments, UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardOutput = true, RedirectStandardError = true
            };
        }
    }
}
