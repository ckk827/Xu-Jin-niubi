$referenceSkin=@{}
function Save-SeatFrame($label){
 $window.UpdateLayout()
 $bmp=[Windows.Media.Imaging.RenderTargetBitmap]::new(464,608,192,192,[Windows.Media.PixelFormats]::Pbgra32)
 $bmp.Render($window.Content)
 if($label -in 0,980){
  # Compare equivalent parts of the face and belly, allowing for local shading.
  foreach($pair in @(@(95,140),@(180,218),@(345,367),@(385,405))){
   $y=if($label -eq 0){$pair[0]}else{$pair[1]}
   $rgba=[byte[]]::new(4)
   $bmp.CopyPixels([Windows.Int32Rect]::new(232,$y,1,1),$rgba,4,0)
   if($label -eq 0){$referenceSkin[$pair[0]]=$rgba;continue}
   $delta=foreach($i in 0..2){[math]::Abs([int]$rgba[$i]-$referenceSkin[$pair[0]][$i])}
   "Skin at y=$y, absolute BGR difference: $delta"
   if(($delta | Measure-Object -Maximum).Maximum -gt 8){throw 'Stand/sit skin mismatch'}
  }
 }
 $png=[Windows.Media.Imaging.PngBitmapEncoder]::new()
 $png.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($bmp))
 $stream=[IO.File]::Create("$env:TEMP\frog-seat-$label.png")
 try{$png.Save($stream)}finally{$stream.Close()}
 foreach($probe in @(@(232,180,255),@(232,360,255),@(20,20,0))){
  $pixel=[byte[]]::new(4)
  $bmp.CopyPixels([Windows.Int32Rect]::new($probe[0],$probe[1],1,1),$pixel,4,0)
  if([math]::Abs([int]$pixel[3]-$probe[2]) -gt 5){throw "Posture alpha $label $probe $($pixel[3])"}
 }
}
Start-FrogPosture $true
foreach($sample in 0,130,230,265,340,530,980){
 $script:postureStart=$clock.ElapsedMilliseconds-$sample
 Update-FrogPosture
 Save-SeatFrame $sample
}
if(!$script:sitting -or !$seated.IsVisible -or $standing.IsVisible){throw 'sit failed'}
$script:nextTrip=0
$autoWalk.IsChecked=$true
Invoke-FrogStroll
if($walkTimer.IsEnabled){throw 'seated auto walk'}
$autoWalk.IsChecked=$false
$lid.BeginAnimation($sy,$null)
$lid.ScaleY=0
$closed.BeginAnimation($alpha,$null)
$closed.Opacity=1
Save-SeatFrame 'blink'
$lid.ScaleY=1
$closed.Opacity=0
Start-FrogCuriosity 'tilt'
$script:curiousStart-=500
Update-FrogCuriosity
Save-SeatFrame 'tilt'
Stop-FrogCuriosity
Start-FrogWalk -1
if(!$postureTimer.IsEnabled -or $walkTimer.IsEnabled){throw 'stand before walking'}
$script:postureStart-=980
Update-FrogPosture
if($script:sitting -or !$walkTimer.IsEnabled){throw 'walk after standing'}
Stop-FrogWalk
function Wait-FrogSample([int]$duration){
 $end=$clock.ElapsedMilliseconds+$duration
 while($clock.ElapsedMilliseconds -lt $end){
  $window.Dispatcher.Invoke([action]{},[Windows.Threading.DispatcherPriority]::Background)
  Start-Sleep -Milliseconds 12
 }
}
$timer.Stop()
$follow.IsChecked=$false
$seatItem.RaiseEvent([Windows.RoutedEventArgs]::new([Windows.Controls.MenuItem]::ClickEvent))
Wait-FrogSample 1120
if(!$script:sitting -or $postureTimer.IsEnabled -or $lid.ScaleY -ne 1){throw 'real-time sit'}
Invoke-FrogPat
Wait-FrogSample 400
Save-SeatFrame 'pat'
if($heart.Opacity -lt .8){throw 'seated pat'}
Wait-FrogSample 800
Invoke-FrogTickle
Wait-FrogSample 350
Save-SeatFrame 'tickle'
if($laugh.Opacity -lt .8){throw 'seated tickle'}
Wait-FrogSample 1120
Invoke-FrogNap
Wait-FrogSample 2050
Save-SeatFrame 'nap'
if(!$script:napping -or $sleepEyes.Opacity -lt .8){throw 'seated nap'}
Start-FrogPosture $false
Wait-FrogSample 1160
if($script:sitting -or $postureTimer.IsEnabled -or $script:napping -or !$standing.IsVisible){throw 'real-time stand'}
'Posture checks passed'




# A click during the stand-up portion of a walk must cancel onward movement.
Start-FrogPosture $true
$script:postureStart-=1000
Update-FrogPosture
Start-FrogWalk -1
Request-FrogTouch 'tickle'
Request-FrogTouch 'pat'
$script:postureStart-=1000
Update-FrogPosture
Wait-FrogSample 390
if($walkTimer.IsEnabled -or $script:sitting -or $heart.Opacity -lt .8 -or $laugh.Opacity -gt 0){throw 'click during stand'}
Update-FrogMenu
if($goLeft.IsEnabled -or $tiltItem.IsEnabled){throw 'busy menu'}
Wait-FrogSample 850
Invoke-FrogNap
Update-FrogMenu
if(!$tiltItem.IsEnabled -or $napItem.IsEnabled){throw 'wake menu'}
$tiltItem.RaiseEvent([Windows.RoutedEventArgs]::new([Windows.Controls.MenuItem]::ClickEvent))
Wait-FrogSample 500
if($script:napping -or !$tiltPose.IsVisible){throw 'wake into tilt'}
Stop-FrogCuriosity -EaseOut
Request-FrogTouch 'pat'
Wait-FrogSample 360
if($returnTimer.IsEnabled -or $tiltPose.IsVisible -or $frontLayer.Opacity -ne 1 -or $heart.Opacity -lt .8){throw 'tilt interrupt'}
'Interaction handoff checks passed'
