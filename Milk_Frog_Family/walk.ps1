# Auto walks stay near the last manually chosen location.
$script:homeX=$window.Left
$script:nextTrip=0
$script:dragging=$false
function Set-FrogTripDelay {
 $script:nextTrip=$clock.ElapsedMilliseconds+(Get-Random -Minimum 15000 -Maximum 30000)
}
function Invoke-FrogStroll {
 if($script:sitting -or !$autoWalk.IsChecked -or $walkTimer.IsEnabled -or $script:dragging -or
    $touch.IsMouseCaptured -or $menu.IsOpen -or $clock.ElapsedMilliseconds -lt $script:busyUntil -or
    $clock.ElapsedMilliseconds -lt $script:nextTrip -or $clock.ElapsedMilliseconds -ge $script:nextNap){return}
 $lo,$hi=Get-FrogRoom
 $west=$window.Left-[math]::Max($lo,($script:homeX-240))
 $east=[math]::Min($hi,($script:homeX+240))-$window.Left
 if([math]::Max($west,$east) -lt 40){return}
 $dir=if($west -lt 80 -or $east -lt 80){
  if($west -gt $east){-1}else{1}
 }else{Get-Random -InputObject @(-1,1)}
 $room=if($dir -lt 0){$west}else{$east}
 $distance=[math]::Min($room,(40.0*(Get-Random -Minimum 2 -Maximum 6)))
 Start-FrogWalk $dir -Autonomous -Distance $distance
}
$walkTimer=[Windows.Threading.DispatcherTimer]::new()
$walkTimer.Interval=[timespan]::FromMilliseconds(16)
function Stop-FrogWalk {
 if(!$walkTimer.IsEnabled){return}
 $walkTimer.Stop()
 $width=$press.ScaleX
 if($sidePose.Visibility -eq 'Visible'){$width*=.82}
 $sidePose.Visibility='Collapsed'
 $body.Visibility='Visible'
 $script:busyUntil=0
 if($script:walk.auto){
  Set-FrogTripDelay
 }else{
  $script:homeX=$window.Left
  Reset-FrogRest
 }
 Start-FrogMotion $press $sy @(0,$press.ScaleY,85,.976,190,1.006,290,1)
 Start-FrogMotion $press $sx @(0,$width,135,1.01,260,1)
}
function Get-FrogRoom {
 $handle=[Windows.Interop.WindowInteropHelper]::new($window).Handle
 $bounds=[Windows.Forms.Screen]::FromHandle($handle).WorkingArea
 $scale=[Windows.PresentationSource]::FromVisual($window).CompositionTarget.TransformFromDevice.M11
 return @(($bounds.Left*$scale),($bounds.Right*$scale-$window.Width))
}
function Start-FrogWalk([int]$direction,[switch]$Autonomous,[double]$Distance=240) {
 if($walkTimer.IsEnabled){return}
 if(!$Autonomous){Reset-FrogRest}
 if($clock.ElapsedMilliseconds -lt $script:busyUntil){return}
 if($script:sitting){Start-FrogPosture $false $direction;return}
 $leftEdge,$rightEdge=Get-FrogRoom
 $space=if($direction -lt 0){$window.Left-$leftEdge}else{$rightEdge-$window.Left}
 $space=[math]::Min($Distance,$space)
 if($space -lt 1){return}
 Complete-FrogTilt
 $steps=[int][math]::Min(6.0,[math]::Ceiling($space/40))
 $script:walk=@{start=$clock.ElapsedMilliseconds; x=$window.Left; dir=$direction; auto=$Autonomous.IsPresent; count=($steps+1); stride=[math]::Min(40.0,$space/$steps)}
 $script:busyUntil=[long]::MaxValue
 $face.ScaleX=-$direction
 # Match the apparent width of the side view when changing direction.
 Start-FrogMotion $press $sy @(0,$press.ScaleY,135,.976,270,1)
 Start-FrogMotion $press $sx @(0,$press.ScaleX,135,.905,290,1)
 $walkTimer.Start()
}
function Update-FrogWalk {
 $w=$script:walk
 $elapsed=$clock.ElapsedMilliseconds-$w.start
 if($elapsed -lt 135){return}
 if($sidePose.Visibility -ne 'Visible'){
  $body.Visibility='Collapsed'
  $sidePose.Visibility='Visible'
  Start-FrogMotion $press $sx @(0,($press.ScaleX/.82),155,1)
 }
 $phase=[math]::Max(0.0,($elapsed-235)/345.0)
 if($phase -ge $w.count){
  $window.Left=$w.x+$w.dir*$w.stride*($w.count-1)
  Stop-FrogWalk
  return
 }
 $step=[math]::Floor($phase)
 $t=$phase-$step
 $lift=[math]::Sin([math]::PI*$t)
 $swing=$t*$t*(3-2*$t)
 # Feet meet at the beginning and end. The supporting foot stays planted.
 $from=if($step -eq 0){0}else{.5}
 $to=if($step -eq ($w.count-1)){0}else{.5}
 # Half steps accelerate from rest and brake into the final planted foot.
 $progress=$step-$from+($from+$to)*$t
 if($step -eq 0){$progress=.5*$t*$t}
 elseif($step -eq $w.count-1){$progress=$step-.5*(1-$t)*(1-$t)}
 $window.Left=$w.x+$w.dir*$w.stride*$progress
 $plant,$moving=if($step%2){$nearFoot,$farFoot}else{$farFoot,$nearFoot}
 $unit=$w.stride*580/$window.Width
 $plant.X=$unit*($progress-$step)
 $moving.X=$plant.X+$unit*2*($from-($from+$to)*$swing)
 $plant.Y=0
 $moving.Y=-39*$lift*$lift
 $bob.Y=-14*$lift*$lift
 $lean.Angle=-2.3*$lift
}
$walkTimer.Add_Tick({Update-FrogWalk})





