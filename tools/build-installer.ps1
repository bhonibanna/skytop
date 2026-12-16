[CmdletBinding(DefaultParameterSetName='Publisher')]
param(
    [Parameter(Mandatory=$true, ParameterSetName='Unsigned')][switch]$Unsigned,
    [Parameter(Mandatory=$true, ParameterSetName='Preview')][switch]$TestCertificate,
    [Parameter(Mandatory=$true, ParameterSetName='Publisher')][ValidatePattern('^[A-Fa-f0-9]{40}$')][string]$Thumbprint,
    [Parameter(Mandatory=$true, ParameterSetName='Publisher')][uri]$TimestampServer
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$exe = Join-Path $root 'Skytop-Setup.exe'
if (Test-Path $exe) { throw 'Use a clean build directory' }
$temp = Join-Path ([IO.Path]::GetTempPath()) ([Guid]::NewGuid().ToString())
New-Item -ItemType Directory $temp | Out-Null
$cert = $null
try {
    $zip = Join-Path $temp 'payload.zip'
    python "$PSScriptRoot\package_preview.py" $zip
    if ($LASTEXITCODE) { throw 'Packaging failed' }
    $out = Join-Path $temp 'Skytop-Setup.exe'
    & "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /platform:x64 /target:winexe "/out:$out" /reference:System.IO.Compression.FileSystem.dll /reference:System.Windows.Forms.dll /reference:System.Drawing.dll "/resource:$zip,preview" "$PSScriptRoot\Setup.cs"
    if ($LASTEXITCODE) { throw 'Compilation failed' }
    if ($Unsigned) {
        Move-Item $out $exe
        return
    }
    $options = @{}
    if ($TestCertificate) {
        $cert = New-SelfSignedCertificate -Type CodeSigningCert -Subject 'CN=Skytop CI Test Only' -CertStoreLocation Cert:\CurrentUser\My -KeyExportPolicy NonExportable
    } else {
        if ($TimestampServer.Scheme -ne 'https') { throw 'HTTPS timestamp required' }
        $cert = Get-Item "Cert:\CurrentUser\My\$Thumbprint"
        $options.TimestampServer = $TimestampServer.AbsoluteUri
    }
    $null = Set-AuthenticodeSignature -FilePath $out -Certificate $cert -HashAlgorithm SHA256 @options
    $sig = Get-AuthenticodeSignature -FilePath $out
    if ($sig.SignerCertificate.Thumbprint -ne $cert.Thumbprint -or $sig.Status -in 'HashMismatch','NotSigned') { throw 'Signature mismatch' }
    if (!$TestCertificate -and ($sig.Status -ne 'Valid' -or !$sig.TimeStamperCertificate)) { throw 'Publisher verification failed' }
    Write-Output "SIGNATURE_RESULT test=$TestCertificate trust=$($sig.Status)"
    Move-Item $out $exe
} finally {
    if ($TestCertificate -and $cert) { Remove-Item "Cert:\CurrentUser\My\$($cert.Thumbprint)" -DeleteKey }
    Remove-Item -Recurse -Force $temp
}
