$ErrorActionPreference = 'Stop'
$notebookRoot = [IO.Path]::GetFullPath('D:\STM32CubeIDE_1.19.0\final\output\lab_notebook_20261207\ECE445_Lab_Notebook_Package')
$notebookDocx = Join-Path $notebookRoot 'ECE445_Team29_Zhenyu_Zhang_Lab_Notebook.docx'
$notebookPdf = Join-Path $notebookRoot 'ECE445_Team29_Zhenyu_Zhang_Lab_Notebook.pdf'
if (-not (Test-Path -LiteralPath $notebookDocx)) { throw 'The generated notebook DOCX is missing.' }
$notebookWord = $null
$notebookDocument = $null
try {
    $notebookWord = New-Object -ComObject Word.Application
    $notebookWord.Visible = $false
    $notebookWord.DisplayAlerts = 0
    $notebookWord.AutomationSecurity = 3
    $notebookDocument = $notebookWord.Documents.Open($notebookDocx, $false, $true, $false)
    $notebookDocument.Repaginate()
    [void]$notebookDocument.Fields.Update()
    $notebookDocument.ExportAsFixedFormat($notebookPdf, 17)
    $notebookPages = $notebookDocument.ComputeStatistics(2)
    [pscustomobject]@{PDF=$notebookPdf;Pages=$notebookPages;Renderer='Microsoft Word native PDF export'} | ConvertTo-Json
} finally {
    if ($notebookDocument) {
        $notebookDocument.Close(0)
        [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($notebookDocument)
    }
    if ($notebookWord) {
        try { $notebookWord.Quit() }
        catch [Runtime.InteropServices.COMException] {
            if ($_.Exception.HResult -ne -2147023174) { throw }
        }
        [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($notebookWord)
    }
}
