using System;
using System.Globalization;
using System.IO;
using System.Text;
using System.Text.RegularExpressions;

namespace ElectronicNose
{
    internal enum LineKind { Other, Invalid, Sample }

    internal static class CaptureData
    {
        internal const string Header = "ch0_mv,ch1_mv,ch2_mv,ch3_mv,temperature_c,humidity_rh_pct";
        private static readonly CultureInfo Invariant = CultureInfo.InvariantCulture;
        private static readonly Regex RawStart = new Regex(@"^[0-9]+,", RegexOptions.CultureInvariant);
        private static readonly Regex Formatted = new Regex(
            @"^(?:\[\d{2}:\d{2}:\d{2}\]\s+)?MCU=\d+ms raw=\[(?<raw>[^\]]*)\] mV=\[(?<mv>[^\]]*)\] T=(?<temperature>\S+) RH=(?<humidity>\S+) VDDA=(?<vdda>\S+) valid\(ADC/V/SHT\)=(?<valid>[01]/[01]/[01]) err\(ADC/SHT\)=(?<errors>\d+/\d+)$",
            RegexOptions.CultureInvariant);

        internal static LineKind Decode(string line, bool featureCsv, out string[] sample)
        {
            sample = null;
            line = line.Trim();
            if (line.Length == 0) return LineKind.Other;

            if (RawStart.IsMatch(line))
            {
                string[] fields = line.Split(',');
                if (featureCsv && fields.Length == 6)
                    return Normalize(fields, out sample);

                if (fields.Length != 17) return LineKind.Invalid;
                var values = new long[fields.Length];
                for (int i = 0; i < fields.Length; i++)
                {
                    if (!long.TryParse(fields[i], NumberStyles.Integer, Invariant, out values[i]) ||
                        values[i] < (i == 10 ? int.MinValue : 0L) || values[i] > uint.MaxValue)
                        return LineKind.Invalid;
                }
                for (int i = 1; i <= 4; i++)
                    if (values[i] > 4095) return LineKind.Invalid;
                if (values[12] != 1 || values[13] != 1 || values[14] != 1 || values[15] != 0 || values[16] != 0)
                    return LineKind.Invalid;

                var features = new string[6];
                Array.Copy(fields, 5, features, 0, 4);
                if (!MeasuredMv(values[4], values[9], out features[3])) return LineKind.Invalid;
                features[4] = (values[10] / 100m).ToString(Invariant);
                features[5] = (values[11] / 100m).ToString(Invariant);
                return Normalize(features, out sample);
            }

            Match formatted = Formatted.Match(line);
            if (!formatted.Success)
                return line.IndexOf("MCU=", StringComparison.Ordinal) >= 0 ? LineKind.Invalid : LineKind.Other;
            if (formatted.Groups["valid"].Value != "1/1/1" || formatted.Groups["errors"].Value != "0/0")
                return LineKind.Invalid;
            string[] voltages = formatted.Groups["mv"].Value.Split(',');
            string[] raw = formatted.Groups["raw"].Value.Split(',');
            string temp = formatted.Groups["temperature"].Value;
            string humidity = formatted.Groups["humidity"].Value;
            string vdda = formatted.Groups["vdda"].Value;
            if (voltages.Length != 4 || raw.Length != 4 || !temp.EndsWith("C", StringComparison.Ordinal) ||
                !humidity.EndsWith("%", StringComparison.Ordinal) || !vdda.EndsWith("mV", StringComparison.Ordinal))
                return LineKind.Invalid;
            long ch3Raw;
            long vddaMv;
            if (!long.TryParse(raw[3], NumberStyles.Integer, Invariant, out ch3Raw) ||
                !long.TryParse(vdda.Substring(0, vdda.Length - 2), NumberStyles.Integer, Invariant, out vddaMv) ||
                !MeasuredMv(ch3Raw, vddaMv, out voltages[3])) return LineKind.Invalid;
            return Normalize(new[] { voltages[0], voltages[1], voltages[2], voltages[3],
                temp.Substring(0, temp.Length - 1), humidity.Substring(0, humidity.Length - 1) }, out sample);
        }

        private static bool MeasuredMv(long raw, long vddaMv, out string measured)
        {
            measured = null;
            if (raw < 0 || raw > 4095 || vddaMv < 2400 || vddaMv > 3600) return false;
            // Recover the ADC-pin voltage from both original and legacy gain firmware packets.
            measured = ((raw * vddaMv + 2047) / 4095).ToString(Invariant);
            return true;
        }

        private static LineKind Normalize(string[] fields, out string[] sample)
        {
            sample = null;
            var result = new string[6];
            for (int i = 0; i < 4; i++)
            {
                int mv;
                // Older six-column CSVs can contain CH3 readings with up to 1.200x gain.
                int maxMv = i == 3 ? 4320 : 3600;
                if (!int.TryParse(fields[i], NumberStyles.Integer, Invariant, out mv) || mv < 0 || mv > maxMv)
                    return LineKind.Invalid;
                result[i] = mv.ToString(Invariant);
            }
            decimal temperature;
            decimal humidity;
            const NumberStyles DecimalStyle = NumberStyles.AllowLeadingSign | NumberStyles.AllowDecimalPoint;
            if (!decimal.TryParse(fields[4].Trim(), DecimalStyle, Invariant, out temperature) ||
                !decimal.TryParse(fields[5].Trim(), DecimalStyle, Invariant, out humidity) ||
                temperature < -45m || temperature > 130m || humidity < 0m || humidity > 100m)
                return LineKind.Invalid;
            result[4] = temperature.ToString("0.00", Invariant);
            result[5] = humidity.ToString("0.00", Invariant);
            sample = result;
            return LineKind.Sample;
        }

        internal static int ReadHistory(string path, Action<string[]> onSample, out int skipped)
        {
            int count = 0;
            skipped = 0;
            bool featureCsv = false;
            using (var source = new StreamReader(path, Encoding.UTF8, true))
            {
                string line;
                while ((line = source.ReadLine()) != null)
                {
                    if (line.Trim() == Header)
                    {
                        featureCsv = true;
                        continue;
                    }
                    string[] row;
                    LineKind kind = Decode(line, featureCsv, out row);
                    if (kind == LineKind.Sample)
                    {
                        onSample(row);
                        count++;
                    }
                    else if (kind == LineKind.Invalid) skipped++;
                }
            }
            return count;
        }

        internal static int ConvertHistory(string source, string destination, out int skipped)
        {
            string target = Path.GetFullPath(destination);
            if (File.Exists(target)) throw new IOException("The output CSV already exists. Choose a new file name.");
            if (!File.Exists(source)) throw new FileNotFoundException("The log file to convert was not found.", source);
            Directory.CreateDirectory(Path.GetDirectoryName(target));
            string temp = Path.Combine(Path.GetDirectoryName(target), Guid.NewGuid().ToString("N") + ".tmp");
            try
            {
                int rows;
                using (var output = new CsvCapture(temp, false))
                    rows = ReadHistory(source, output.Write, out skipped);
                if (rows == 0) throw new InvalidDataException("No valid data rows were found to export.");
                File.Move(temp, target);
                return rows;
            }
            finally
            {
                if (File.Exists(temp)) File.Delete(temp);
            }
        }
    }

    internal sealed class CsvCapture : IDisposable
    {
        private readonly StreamWriter writer;

        internal CsvCapture(string path, bool flushEveryRow)
        {
            var file = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.Read);
            writer = new StreamWriter(file, new UTF8Encoding(false));
            try
            {
                writer.AutoFlush = flushEveryRow;
                writer.WriteLine(CaptureData.Header);
            }
            catch
            {
                writer.Dispose();
                throw;
            }
        }

        internal void Write(string[] row)
        {
            writer.WriteLine(string.Join(",", row));
        }

        public void Dispose()
        {
            writer.Dispose();
        }
    }
}
