$shell = New-Object -ComObject WScript.Shell
$item = Get-ChildItem -LiteralPath "C:\Users\Gyan4\AppData\Roaming\Microsoft\Windows\Recent" -Filter "*16.3.lnk" | Select-Object -First 1
if ($item) {
    $lnk = $shell.CreateShortcut($item.FullName)
    "Lnk:        " + $item.Name
    "TargetPath: " + $lnk.TargetPath
    "Exists:     " + (Test-Path -LiteralPath $lnk.TargetPath)
    "WorkingDir: " + $lnk.WorkingDirectory
} else {
    "no lnk found"
}
