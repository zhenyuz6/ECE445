$ErrorActionPreference = 'Stop'
$docxPath = 'D:\STM32CubeIDE_1.19.0\final\output\individual_progress_report\ECE445_Team29_Zhenyu_Zhang_Individual_Progress_Report.docx'
$pdfPath = [System.IO.Path]::ChangeExtension($docxPath, '.pdf')
$wordApp = $null
$reportDocument = $null
$ownsEmptyInstance = $false
try {
    $wordApp = New-Object -ComObject Word.Application
    $ownsEmptyInstance = ($wordApp.Documents.Count -eq 0)
    if ($ownsEmptyInstance) {
        $wordApp.Visible = $false
        $wordApp.DisplayAlerts = 0
        $wordApp.AutomationSecurity = 3
    }
    $reportDocument = $wordApp.Documents.Open($docxPath, $false, $false, $false)
    $reportDocument.Fields.Update() | Out-Null
    foreach ($tocItem in $reportDocument.TablesOfContents) { $tocItem.Update() }
    $reportDocument.Repaginate()
    $reportDocument.Fields.Update() | Out-Null
    foreach ($tocItem in $reportDocument.TablesOfContents) { $tocItem.UpdatePageNumbers() }
    $reportDocument.Save()
    $pageCount = $reportDocument.ComputeStatistics(2)
    $reportDocument.ExportAsFixedFormat($pdfPath, 17, $false, 0, 0, 1, 9999, 0, $true, $true, 1, $true, $true, $false)
    Write-Output ('PDF: ' + $pdfPath)
    Write-Output ('Pages: ' + $pageCount)
}
finally {
    if ($null -ne $reportDocument) {
        $reportDocument.Close(0)
        [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($reportDocument)
    }
    if ($null -ne $wordApp) {
        try {
            if ($ownsEmptyInstance -and $wordApp.Documents.Count -eq 0) { $wordApp.Quit() }
        } catch {
            # Some Office configurations exit automatically when the last document closes.
            if ($_.Exception.HResult -ne -2147023174) { Write-Verbose $_.Exception.Message }
        }
        try { [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($wordApp) } catch {}
    }
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
}
