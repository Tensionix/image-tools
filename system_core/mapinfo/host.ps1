param([Parameter(Mandatory=$true)][string]$Folder)
$Job="batch"
$ErrorActionPreference='Stop'
$lab=$Folder
Add-Type -TypeDefinition @'
using System;
using System.Reflection;
using System.Runtime.InteropServices;
public class MiRun {
 [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr hwnd,out uint pid);
 Type t=Type.GetTypeFromProgID("MapInfo.Application.1500",true);
 object obj;
 public MiRun(){obj=Activator.CreateInstance(t);}
 public void Do(string s){t.InvokeMember("Do",BindingFlags.InvokeMethod,null,obj,new object[]{s});}
 public string Eval(string s){return (string)t.InvokeMember("Eval",BindingFlags.InvokeMethod,null,obj,new object[]{s});}
 public uint GetPid(int hwnd){uint pid; GetWindowThreadProcessId(new IntPtr(hwnd),out pid); return pid;}
 public void Release(){Marshal.FinalReleaseComObject(obj);}
}
'@
$log=Join-Path $lab ($Job+'.log')
[Threading.Thread]::CurrentThread.CurrentCulture=[Globalization.CultureInfo]::InvariantCulture
# Keep a single writer open while the engine tails the log for cancellation and recovery.
$stream=[IO.File]::Open($log,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::ReadWrite)
$writer=[IO.StreamWriter]::new($stream,[Text.UTF8Encoding]::new($false))
$writer.AutoFlush=$true
function Record([string]$line){$writer.WriteLine(("{0:HH:mm:ss.fff} {1}" -f (Get-Date),$line))}
function Cmd([string]$cmd){Record $cmd; $null=$app.Do($cmd)}
function Query([string]$cmd){$r=$app.Eval($cmd);Record "$cmd => $r";return $r}
$own=$false
try {
 # Serialize only COM creation and PID attribution. The renders run concurrently.
 $gate=[Threading.Mutex]::new($false,'Local\AudionImageTools_MapInfo15_Start')
 $locked=$false
 try {
  try {$locked=$gate.WaitOne(120000)} catch [Threading.AbandonedMutexException] {$locked=$true}
  if(!$locked){throw 'Timeout waiting for MapInfo startup'}
  if(Test-Path -LiteralPath "$lab\stop"){throw 'Cancelled'}
  $before=@(Get-Process Mapinfow -ErrorAction SilentlyContinue | ForEach-Object {$_.Id})
  Record "new COM, existing=$before"
  $app=New-Object MiRun
  $new=@(Get-Process Mapinfow -ErrorAction Stop | Where-Object {$before -notcontains $_.Id})
  if($new.Count -ne 1){throw "no unique new MapInfo"}
  $h=[int64](Query 'SystemInfo(9)')
  Record "new PID $($new[0].Id)"
  if($app.GetPid($h) -ne $new[0].Id){throw "PID mismatch"}
  $own=$true
  Record "owned $($new[0].Id) $($new[0].StartTime.ToFileTimeUtc())"
 } finally {
  if($locked){$gate.ReleaseMutex()}
  $gate.Dispose()
 }
 $null=Query 'NumWindows()'
 $null=Query 'NumTables()'
 foreach($cfg in (Get-Content -LiteralPath "$lab\$Job.json" -Raw -Encoding UTF8 | ConvertFrom-Json)){
   if(Test-Path -LiteralPath "$lab\stop"){throw 'Cancelled'}
   if($cfg.pen_sha -and !$cfg.partial){
    $penFile=Query 'LocateFile$(3)'
    $hasher=[System.Security.Cryptography.SHA256]::Create()
    try{$digest=[BitConverter]::ToString($hasher.ComputeHash([IO.File]::ReadAllBytes($penFile))).Replace('-','')}
    finally{$hasher.Dispose()}
    if($digest -ne $cfg.pen_sha){throw 'MapInfo PEN mismatch'}
    Record "PEN verified $($cfg.pen_sha)"
   }
   if($cfg.wor){
    if([int]$app.Eval('NumTables()') -gt 0){if($cfg.partial){Cmd "Close Window $id"}else{Cmd 'Close All'}}
    $file=Join-Path $lab ($cfg.wor+'.wor')
    Cmd ('Run Application "'+$file+'"')
    Start-Sleep -Milliseconds 120
    $null=Query 'NumTables()'
    $n=[int](Query 'NumWindows()')
    $id=0
    for($i=1;$i -le $n;$i++){
     $win=$app.Eval("WindowID($i)")
     if($app.Eval("WindowInfo($win,3)") -eq '3'){$id=$win;break}
    }
    if(!$id){throw "no layout"}
    $null=Query "WindowInfo($id,10)"
    Cmd 'Set Paper Units "mm"'
    Cmd 'Set CoordSys Layout Units "mm"'
    Cmd ('Set Window '+$id+' Printer Name "MapInfo PDF Printer Version 15.0" Orientation Portrait Papersize 9 Margins Left 0 Right 0 Top 0 Bottom 0 Units "mm"')
    $flags=if($null -eq $cfg.flags){@('rop','truecolor')}else{$cfg.flags}
    $color=if($flags -contains 'truecolor'){'On'}else{'Off'}
    $raster=if($flags -contains 'rop'){'ROP'}else{'Device'}
    $vector=if($flags -contains 'internal'){'Internal'}else{'Device'}
    Cmd "Set Window $id Printer Export TrueColor $color Dither Halftone Transparency Raster $raster Vector $vector Antialiasing Off Threshold 0 MaskSize 2 Filter 2"
    $paper=@(foreach($code in 21,22,24,25,26,27,28){Query "WindowInfo($id,$code)"})
    if($paper[0] -ne 'MapInfo PDF Printer Version 15.0' -or $paper[1] -ne '1' -or $paper[2] -ne '9'){throw "Unexpected printer or page"}
    foreach($n in $paper[3..6]){if([double]$n -ne 0){throw 'Unexpected printer margin'}}
   }
   if($cfg.layout){ Cmd "Set Layout Window $id $($cfg.layout)" }
   if($cfg.png){
    $path=Join-Path $lab ($cfg.png+'.png')
    if(Test-Path -LiteralPath $path){throw "duplicate $path"}
    Cmd ('Save Window '+$id+' As "'+$path+'" Type "PNG" '+$cfg.size+' Resolution '+$cfg.dpi)
    Record "saved $($cfg.png) $((Get-Item -LiteralPath $path).Length)"
   }
 }
 Record 'success'
} catch {
 $cause=$_.Exception.GetBaseException()
 $reason=("0x{0:X8} " -f $cause.HResult)+$cause.Message
 if($own -and $new[0].HasExited){$reason="RENDERER_EXITED "+$reason}
 Record ("ERROR "+$reason.Substring(0,[Math]::Min(530,$reason.Length)))
 exit 1
}
finally {
 try {
   if($own){try{$null=$app.Do('End MapInfo')}catch{Record $_.Exception.Message}}
   if($app){$app.Release()}
   Record 'end'
 } finally {$writer.Dispose()}
}
