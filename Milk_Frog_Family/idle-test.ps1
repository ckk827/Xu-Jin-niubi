$timer.Stop()
Wait-FrogSample 1700
$script:nextNap=$clock.ElapsedMilliseconds+45000
$deadline=$script:nextNap
$script:nextPlay=0
$script:nextPlayKind='stretch'
$script:holding=$true
Invoke-FrogPlay
if($curiosityTimer.IsEnabled){throw 'Played while held'}
$script:holding=$false
Invoke-FrogPlay
Wait-FrogSample 1040
if($script:curious -ne 'stretch' -or !$tiltPose.IsVisible -or $lid.ScaleY -gt .05 -or $press.ScaleY -lt 1.03){throw 'Stretch failed'}
Save-SeatFrame 'stretch'
Wait-FrogSample 1400
if($tiltPose.IsVisible -or $script:nextNap -ne $deadline -or $script:nextPlayKind -ne 'wave'){throw 'Stretch reset'}
Start-FrogPosture $true
Finish-TestPosture
Wait-FrogSample 560
$script:nextPlay=0
Invoke-FrogPlay
Wait-FrogSample 610
if($script:curious -ne 'wave' -or $littleHeart.Opacity -lt .9 -or !$script:sitting){throw 'Seated greeting failed'}
Save-SeatFrame 'wave'
Stop-FrogCuriosity -EaseOut
Request-FrogTouch 'pat'
Wait-FrogSample 380
if($heart.Opacity -lt .9 -or $littleHeart.Opacity -gt 0 -or $tiltPose.IsVisible){throw 'Greeting interrupted pat'}
Wait-FrogSample 800
$autoPlay.IsChecked=$false
$script:nextPlay=0
Invoke-FrogPlay
if($curiosityTimer.IsEnabled){throw 'Interaction disabled'}
$autoPlay.IsChecked=$true
if($script:nextPlay -le $clock.ElapsedMilliseconds){throw 'Missing delay'}
if((Get-FrogApproach ([Windows.Vector]::new(-350,0)) 65 240) -ne -65 -or
   (Get-FrogApproach ([Windows.Vector]::new(220,0)) 140 240) -ne 56 -or
   (Get-FrogApproach ([Windows.Vector]::new(170,0)) 140 240) -ne 0 -or
   (Get-FrogApproach ([Windows.Vector]::new(350,700)) 140 240) -ne 0){throw 'Approach limits'}
# Run the actual dispatcher without forcing either gesture deadline.
$script:nextNap=$clock.ElapsedMilliseconds+45000
$timer.Start()
$started=$clock.ElapsedMilliseconds
foreach($expected in 'stretch','wave'){
 while($script:curious -ne $expected -and $clock.ElapsedMilliseconds-$started -lt 23000){
  Wait-FrogSample 100
 }
 if($script:curious -ne $expected){throw "Missing scheduled $expected"}
 "Scheduled $expected at $($clock.ElapsedMilliseconds-$started) ms"
}
$timer.Stop()
Stop-FrogCuriosity
Start-FrogPosture $false
Finish-TestPosture
$lo,$hi=Get-FrogRoom
$window.Left=($lo+$hi)/2
$autoWalk.IsChecked=$true
$script:nextTrip=$clock.ElapsedMilliseconds+30000
# Simulate a pointer outside the old range while ordinary walking is on cooldown.
function Get-FrogPointerOffset {return [Windows.Vector]::new(-750,350)}
$follow.IsChecked=$false
Invoke-FrogStroll
if($walkTimer.IsEnabled){throw 'Approach with tracking disabled'}
$follow.IsChecked=$true
Invoke-FrogStroll
if(!$walkTimer.IsEnabled -or $script:walk.dir -ne -1){throw 'No independent approach'}
Stop-FrogWalk
Invoke-FrogStroll
if($walkTimer.IsEnabled){throw 'Approach cooldown bypassed'}
$autoWalk.IsChecked=$false
'Idle interaction checks passed'
