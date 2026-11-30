param([Parameter(Mandatory)][string]$SessionPath)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$allowed=[IO.Path]::GetFullPath((Join-Path $root 'config/private'))+[IO.Path]::DirectorySeparatorChar
$path=[IO.Path]::GetFullPath($SessionPath)
if(!$path.StartsWith($allowed,[StringComparison]::OrdinalIgnoreCase)){throw 'Sessão fora da pasta privada.'}
$dir=Split-Path $path -Parent
$session=Get-Content $path -Raw|ConvertFrom-Json -DateKind String
if([DateTimeOffset]::UtcNow-ge[DateTimeOffset]::Parse($session.expiresAt)){throw 'Sessão expirada.'}
$props=@{};foreach($line in(Get-Content(Join-Path $dir 'resources/nexo-temporary-session.properties'))){if($line-match'^([^=]+)=(.*)$'){$props[$Matches[1]]=$Matches[2]}}
$access=Get-Content (Join-Path $root 'config/private/desk-skala/access.json') -Raw|ConvertFrom-Json
$desk=Get-Content (Join-Path $root 'config/private/desk-skala/session.json') -Raw|ConvertFrom-Json
$oldIngress=$session.processes|Where-Object {$p=Get-Process -Id $_.id -ErrorAction SilentlyContinue;$p -and $p.ProcessName-eq'java' -and $p.StartTime.ToUniversalTime().Ticks-eq([DateTimeOffset]$_.startedAt).UtcTicks}|Select-Object -First 1
if(!$oldIngress){throw 'Ingresso gerenciado não identificado.'}
Stop-Process -Id $oldIngress.id
$oldFront=$env:NEXO_INGRESS_FRONT_AUTH;$oldBack=$env:NEXO_INGRESS_BACK_AUTH;$oldExpiry=$env:NEXO_INGRESS_EXPIRY
try{
 $env:NEXO_INGRESS_FRONT_AUTH='Basic '+[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($props.principal+':'+$props.password))
 $env:NEXO_INGRESS_BACK_AUTH='Basic '+[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($access.principal+':'+$access.password))
 $env:NEXO_INGRESS_EXPIRY=$session.expiresAt
 $stamp=[Guid]::NewGuid().ToString('N')
 $new=Start-Process java -ArgumentList @('-Djdk.net.unixdomain.tmpdir=target','-cp','target/classes','br.com.zaya.engineering.nexo.monitoring.CollectorIngress','18086',"$($desk.port)") -WorkingDirectory $root -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $dir "ingress-$stamp.stdout.log") -RedirectStandardError (Join-Path $dir "ingress-$stamp.stderr.log")
 $session.processes=@($session.processes|Where-Object id -ne $oldIngress.id)+@(@{id=$new.Id;startedAt=$new.StartTime.ToUniversalTime().ToString('o')})
 $session|Add-Member -NotePropertyName currentIngressLog -NotePropertyValue ("ingress-$stamp.stdout.log") -Force
 $session|ConvertTo-Json -Depth 8|Set-Content $path
 for($i=0;$i-lt 20;$i++){try{$r=Invoke-WebRequest http://127.0.0.1:18086/health -Headers @{Authorization=$env:NEXO_INGRESS_FRONT_AUTH} -TimeoutSec 2;Write-Output ('Ingresso atualizado: HTTP '+$r.StatusCode);return}catch{Start-Sleep -Milliseconds 250}}
 throw 'Ingresso não ficou pronto.'
}finally{$env:NEXO_INGRESS_FRONT_AUTH=$oldFront;$env:NEXO_INGRESS_BACK_AUTH=$oldBack;$env:NEXO_INGRESS_EXPIRY=$oldExpiry}
