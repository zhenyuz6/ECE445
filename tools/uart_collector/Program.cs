using System;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Text.RegularExpressions;
using System.Windows.Forms;

namespace ElectronicNose
{
    internal static class Program
    {
        internal static readonly string Workspace = Path.GetFullPath(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "..", ".."));
        internal static readonly string DataDirectory = Path.Combine(Workspace, "output", "banana_training");

        [STAThread]
        private static int Main(string[] args)
        {
            EnglishUi.Initialize();
            if (args.Length == 0)
            {
                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);
                Application.Run(new CollectorForm());
                return 0;
            }

            try
            {
                if (args[0] == "record" && (args.Length == 2 || args.Length == 3))
                {
                    int duration = args.Length == 3 ? int.Parse(args[2], CultureInfo.InvariantCulture) : 0;
                    if (duration < 0) throw new ArgumentException("Duration must be zero or a positive number of seconds.");
                    return Record(args[1], duration);
                }
                if (args[0] == "convert" && args.Length == 3)
                {
                    int skipped;
                    int count = CaptureData.ConvertHistory(args[1], args[2], out skipped);
                    Console.WriteLine("Exported {0} rows; skipped {1} invalid rows. {2}", count, skipped, Path.GetFullPath(args[2]));
                    return 0;
                }
                Console.WriteLine("Collect-UART.cmd                            Open desktop collector");
                Console.WriteLine("Collect-UART.cmd record <new.csv> [seconds] Capture COM3. Ctrl+C stops.");
                Console.WriteLine("Collect-UART.cmd convert <log|bin|csv> <new.csv>");
                return args[0] == "--help" || args[0] == "-h" ? 0 : 2;
            }
            catch (Exception error)
            {
                Console.Error.WriteLine(error.Message);
                return 1;
            }
        }

        internal static Process MakeReader(string port, int duration)
        {
            if (!Regex.IsMatch(port, @"^COM[1-9][0-9]*$", RegexOptions.CultureInvariant))
                throw new ArgumentException("Enter a serial port name such as COM3.");
            string reader = Path.Combine(Workspace, "tools", "uart_reader", "uart_reader.exe");
            if (!File.Exists(reader)) throw new FileNotFoundException("The UART reader executable was not found.", reader);
            return new Process
            {
                StartInfo = new ProcessStartInfo
                {
                    FileName = reader,
                    Arguments = "--port " + port + " --baud 115200 --raw --duration " + duration.ToString(CultureInfo.InvariantCulture),
                    UseShellExecute = false,
                    CreateNoWindow = true,
                    RedirectStandardOutput = true,
                    RedirectStandardError = true
                }
            };
        }

        internal static void StopReader(Process process)
        {
            try { if (!process.HasExited) process.Kill(); }
            catch (InvalidOperationException) { }
        }

        private static int Record(string path, int duration)
        {
            path = Path.GetFullPath(path);
            if (File.Exists(path)) throw new IOException("Output CSV already exists. Choose a new file name.");
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            using (Process reader = MakeReader("COM3", duration))
            {
                int rows = 0;
                CsvCapture output = null;
                bool canceled = false;
                ConsoleCancelEventHandler stop = delegate(object sender, ConsoleCancelEventArgs e)
                {
                    e.Cancel = true;
                    canceled = true;
                    StopReader(reader);
                };
                reader.ErrorDataReceived += delegate(object sender, DataReceivedEventArgs e)
                {
                    if (e.Data != null) Console.Error.WriteLine(e.Data);
                };
                reader.Start();
                Console.CancelKeyPress += stop;
                try
                {
                    reader.BeginErrorReadLine();
                    string line;
                    while ((line = reader.StandardOutput.ReadLine()) != null)
                    {
                        string[] row;
                        if (CaptureData.Decode(line, false, out row) != LineKind.Sample) continue;
                        if (output == null)
                        {
                            output = new CsvCapture(path, true);
                            Console.WriteLine(CaptureData.Header);
                        }
                        output.Write(row);
                        Console.WriteLine(string.Join(",", row));
                        rows++;
                    }
                    reader.WaitForExit();
                    Console.Error.WriteLine(rows == 0 ? "No valid rows. No CSV was created." : "Saved " + rows + " rows to " + path);
                    return canceled ? 0 : reader.ExitCode != 0 ? reader.ExitCode : rows == 0 ? 1 : 0;
                }
                finally
                {
                    Console.CancelKeyPress -= stop;
                    StopReader(reader);
                    if (output != null) output.Dispose();
                }
            }
        }
    }
}
