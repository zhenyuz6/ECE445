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
        public int analysis_start_sample { get; set; }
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
                throw new ArgumentException("Enter a serial port name such as COM3.");
            string reader = Path.Combine(Workspace, "tools", "uart_reader", "uart_reader.exe");
            if (!File.Exists(reader)) throw new FileNotFoundException("The UART reader executable was not found.", reader);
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
            if (fruit != "banana" && fruit != "apple" && fruit != "pear") throw new ArgumentException("Unknown fruit type.");
            return Save(samples, Path.Combine(Workspace, "output", fruit + "_detection"), fruit);
        }

        internal static DetectorResult Predict(string csvPath, string fruit = "banana")
        {
            if (fruit != "banana" && fruit != "apple" && fruit != "pear") throw new ArgumentException("Unknown fruit type.");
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
                    throw new TimeoutException("The classifier timed out.");
                }
                if (process.ExitCode != 0)
                {
                    string detail = errors.GetAwaiter().GetResult().Trim();
                    if (detail.Contains("no sustained sensor rise"))
                        detail = "No sustained sensor rise detected. Insert the fruit and try again.";
                    else if (detail.Contains("readings are required"))
                        detail = "Not enough valid data. Record an empty chamber for about 10 seconds, then insert the fruit and record for about 60 seconds.";
                    throw new InvalidDataException(detail.Length > 0 ? detail : "The classifier did not return a result.");
                }
                var result = new JavaScriptSerializer().Deserialize<DetectorResult>(output.GetAwaiter().GetResult());
                string[] grades = fruit == "banana" ? new[] { "fresh", "normal", "suspect_rotten" }
                    : new[] { "fresh", "oxidized", "uncertain" };
                if (result == null || result.fruit != fruit || Array.IndexOf(grades, result.grade) < 0 ||
                    result.filtered_ch0_mv == null || result.outlier_samples == null || result.features == null)
                    throw new InvalidDataException("The classifier returned an unrecognized result.");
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
