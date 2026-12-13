function Test-FrogPress {
 $script:holding=$true
 $script:down=[Windows.Point]::new(379,190)
 $script:pressPoint=[Windows.Point]::new(300,160)
 $script:pressLeft=$window.Left
 $script:pressTop=$window.Top
 $script:pixelScale=[Windows.PresentationSource]::FromVisual($window).CompositionTarget.TransformFromDevice.M11
 $script:pressedAt=$clock.ElapsedMilliseconds
}
Test-FrogPress
Update-FrogHold 300 162
if($script:dragging){throw 'Click treated as drag'}
$script:pressedAt-=400
Update-FrogHold 300 160
if(!$script:dragging -or !$tiltPose.IsVisible){throw 'Hold failed'}
$script:carryStart-=350
Update-FrogHold 180 100
if([math]::Abs($window.Left-$script:pressLeft+120*$script:pixelScale) -gt 1){throw 'DPI drag failed'}
foreach($i in 1..60){
 $x=300-([int](185+170*[math]::Sin($i*.5)))
 $y=160-([int](95+80*[math]::Cos($i*.7)))
 if(!$dragDriver.Move($x,$y)){throw 'native move failed'}
}
Update-FrogHold 180 100
if([math]::Abs($window.Left-$script:pressLeft+120*$script:pixelScale) -gt 1 -or
   [math]::Abs($window.Top-$script:pressTop+60*$script:pixelScale) -gt 1){throw 'drag endpoint drift'}
Save-SeatFrame 'carry'
$anchor=$window.Left
Stop-FrogHold
if($dragDriver.Move(300,160)){throw 'native drag still active after release'}
if($script:holding -or $script:dragging -or $tiltPose.IsVisible -or $script:homeX -ne $anchor){throw 'Release failed'}
Wait-FrogSample 520
if($jump.Y -ne 0 -or $press.ScaleY -ne 1){throw 'Landing failed'}
Start-FrogPosture $true
$script:postureStart-=1000
Update-FrogPosture
Test-FrogPress
Update-FrogHold 321 160
Set-FrogCarryFrame .14 .06
Save-SeatFrame 'sit-carry'
Stop-FrogHold
if(!$script:sitting -or $frontLayer.Opacity -ne 1){throw 'Seat lost'}
'Carry checks passed'
Start-FrogPosture $false
$script:postureStart-=1000
Update-FrogPosture
$window.Left=$area.Left+50
Start-FrogWalk 1
$script:walk.start-=500
Update-FrogWalk
$eventArgs=[Windows.Input.MouseButtonEventArgs]::new([Windows.Input.Mouse]::PrimaryDevice,0,[Windows.Input.MouseButton]::Left)
Start-FrogHold $touch $eventArgs
if(!$touch.IsMouseCaptured -or $walkTimer.IsEnabled){throw 'walk capture failed'}
$script:pressedAt-=500
Update-FrogHold $script:pressPoint.X $script:pressPoint.Y
if(!$script:dragging){throw 'carry after walking failed'}
$touch.ReleaseMouseCapture()
if($script:dragging -or $holdTimer.IsEnabled -or $script:holding){throw 'lost capture failed'}
'Capture checks passed'

# Deterministic samples exercise reversal, pause and real window travel.
$probeDriver=[FrogDrag]::new($touch,[double[]]$rows)
$probeDriver.Record(0,0,0)
$probeDriver.Record(110,0,30)
$probeDriver.Record(90,0,45)
$probeDriver.Record(50,0,60)
if($probeDriver.Velocity(60).X -ge 0){throw 'release direction'}
if($probeDriver.Velocity(125).Length -ne 0){throw 'pause before release'}
function Test-FrogFlick([int]$distance,[int]$vertical=0){
 Test-FrogPress
 $script:pressedAt-=400
 Start-FrogCarry
 $now=[Diagnostics.Stopwatch]::GetTimestamp()*1000.0/[Diagnostics.Stopwatch]::Frequency
 $dragDriver.Record(300,160,($now-30))
 $dragDriver.Record((300+$distance),(160+$vertical),$now)
 Stop-FrogHold -Released
}
$window.Left=$area.Left+($area.Width-$window.Width)/2
$window.Top=$area.Top+($area.Height-$window.Height)/2
$startX=$window.Left
Test-FrogFlick 2
if($glideTimer.IsEnabled){throw 'slow release drift'}
Test-FrogFlick 120
if(!$glideTimer.IsEnabled){throw 'missing glide'}
if(!$tiltPose.IsVisible){throw "Missing glide pose"}
$launch=$rig.Positions[17].X
Wait-FrogSample 125
if([math]::Abs($rig.Positions[17].X-$launch) -lt 6){throw "Missing horizontal lean"}
Save-SeatFrame "glide"
Wait-FrogSample 550
if($tiltPose.IsVisible -or $frontLayer.Opacity -ne 1){throw "Landing reset failed"}
$travel=$window.Left-$startX
if($travel -lt 10 -or $travel -gt 201 -or $glideTimer.IsEnabled -or $script:homeX -ne $window.Left){throw "glide range $travel"}
Test-FrogFlick -120
Wait-FrogSample 70
Start-FrogHold $touch $eventArgs
$caught=$window.Left
Stop-FrogHold
Wait-FrogSample 180
if($glideTimer.IsEnabled -or $window.Left -ne $caught){throw 'regrab failed'}
$window.Left=$area.Right-$window.Width-12
Test-FrogFlick 140 -90
$edgeStartY=$window.Top
Wait-FrogSample 620
if([math]::Abs($window.Left+$window.Width-$area.Right) -gt 1){throw 'edge clamp'}
if($window.Top -ge ($edgeStartY-20) -or $dragDriver.Active -or $tiltPose.IsVisible){throw "Diagonal slide failed"}
'Glide checks passed'


