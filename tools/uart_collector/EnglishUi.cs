using System.Globalization;
using System.Runtime.InteropServices;
using System.Threading;

namespace ElectronicNose
{
    internal static class EnglishUi
    {
        [DllImport("kernel32.dll")]
        private static extern ushort SetThreadUILanguage(ushort language);

        internal static void Initialize()
        {
            var english = CultureInfo.GetCultureInfo("en-US");
            CultureInfo.DefaultThreadCurrentUICulture = english;
            Thread.CurrentThread.CurrentUICulture = english;
            // Use English resources for native dialogs on this application's UI thread.
            SetThreadUILanguage(0x0409);
        }
    }
}
