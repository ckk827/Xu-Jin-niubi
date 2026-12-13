# Load local PCM clips once, outside the animation and drag loops.
$clips=@{}
$played=@{}
$lastSound=-1000
$muteFile=Join-Path $env:LOCALAPPDATA 'Milk_Frog_Family\sound.txt'
foreach($cue in 'pat','nuzzle','tickle','protest','land'){
 try{
  $data=[IO.File]::ReadAllBytes((Join-Path $PSScriptRoot "sounds\$cue.wav"))
  $player=[System.Media.SoundPlayer]::new([IO.MemoryStream]::new($data,$false))
  $player.Load()
  $clips[$cue]=$player
 }catch{Write-Warning "Unable to load $cue.wav"}
}
$soundItem=[Windows.Controls.MenuItem]::new()
$soundItem.Header='互动音效'
$soundItem.IsCheckable=$true
$soundItem.IsChecked=$true
if(!$Test -and [IO.File]::Exists($muteFile)){
 try{$soundItem.IsChecked=[IO.File]::ReadAllText($muteFile) -ne 'off'}catch{}
}
$landingTimer=[Windows.Threading.DispatcherTimer]::new()
$landingTimer.Interval=[timespan]::FromMilliseconds(110)
function Play-FrogCue([string]$cue){
 if(!$soundItem.IsChecked -or !$clips.ContainsKey($cue)){return}
 $now=$clock.ElapsedMilliseconds
 if($now-$script:lastSound -lt 75 -and $cue -eq $script:lastCue){return}
 $script:lastCue=$cue
 $script:lastSound=$now
 if($Test){$played[$cue]++;return}
 try{$clips[$cue].Play()}catch{Write-Warning "Unable to play $cue"}
}
$landingTimer.Add_Tick({
 $landingTimer.Stop()
 Play-FrogCue land
})
function Save-FrogAudio {
 if($Test){return}
 try{
  [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($muteFile))
  $value=if($soundItem.IsChecked){'on'}else{'off'}
  [IO.File]::WriteAllText($muteFile,$value)
 }catch{Write-Warning 'Unable to save sound preference'}
}
$soundItem.Add_Unchecked({
 $landingTimer.Stop()
 if(!$Test -and $clips.Count){($clips.Values | Select-Object -First 1).Stop()}
 Save-FrogAudio
})
$soundItem.Add_Checked({Save-FrogAudio;Play-FrogCue pat})
$window.Add_Closed({
 $landingTimer.Stop()
 foreach($clip in $clips.Values){$clip.Stream.Dispose();$clip.Dispose()}
})
