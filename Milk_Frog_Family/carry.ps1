# Move the window on pointer input; sample the mesh separately on the timer.
$refs=@([Windows.Window].Assembly.Location,[Windows.UIElement].Assembly.Location,
 [Windows.Point].Assembly.Location,[Windows.Forms.Cursor].Assembly.Location,
 [Drawing.Point].Assembly.Location,'System.dll','System.Xaml.dll')
Add-Type -Path (Join-Path $PSScriptRoot 'FrogDrag.cs') -ReferencedAssemblies $refs
$dragDriver=[FrogDrag]::new($touch,[double[]]$rows)
$holdTimer=[Windows.Threading.DispatcherTimer]::new()
$holdTimer.Interval=[timespan]::FromMilliseconds(16)
$script:holding=$false
$script:dragging=$false
$glideTimer=[Windows.Threading.DispatcherTimer]::new()
$glideTimer.Interval=[timespan]::FromMilliseconds(32)
function Stop-FrogGlide {
 if(!$glideTimer.IsEnabled){return}
 $glideTimer.Stop()
 $dragDriver.CancelGlide()
 Complete-FrogTilt
 $script:homeX=$window.Left
}
# Rendering owns motion. This timer only restores idle UI and handles a
# suspended compositor (for example while the desktop is locked).
$glideTimer.Add_Tick({
 if(!$dragDriver.Active -or $clock.ElapsedMilliseconds-$script:glideStart -gt 950){Stop-FrogGlide}
})

function Set-FrogCarryFrame([double]$seconds,[double]$sway){
 $rig.Positions=$dragDriver.Pose($seconds,$sway,$script:seatAmount,$script:gripY)
}
function Start-FrogCarry {
 if($script:dragging){return}
 Stop-FrogResponse
 $script:tapCount=0
 $script:pendingTouch=''
 $script:walkAfter=0
 Reset-FrogRest
 Complete-FrogTilt
 $dragDriver.Begin($window,$script:pressPoint.X,$script:pressPoint.Y,($clock.ElapsedMilliseconds-$script:pressedAt))
 $script:dragging=$true
 $script:carryStart=$clock.ElapsedMilliseconds
 $script:lastCarryTime=$script:carryStart
 $script:lastCarryX=$window.Left
 $script:sway=0.0
 $script:gripY=[math]::Max(120.0,[math]::Min(560.0,$script:down.Y))
 if(!$postureTimer.IsEnabled){
  $script:busyUntil=0
  foreach($part in $laugh,$heart,$closed){
   Start-FrogMotion $part $alpha @(0,$part.Opacity,115,0)
  }
  Start-FrogMotion $lid $sy @(0,$lid.ScaleY,145,1)
  Start-FrogMotion $press $sx @(0,$press.ScaleX,150,.978,305,1)
  Start-FrogMotion $press $sy @(0,$press.ScaleY,150,1.023,305,1)
 }
 Start-FrogMotion $jump $offsetY @(0,$jump.Y,135,0)
 Set-FrogCarryFrame 0 0
 $tiltPose.Visibility='Visible'
 $frontLayer.Opacity=0
 $touch.Cursor='SizeAll'
}
function Update-FrogHold([double]$screenX,[double]$screenY){
 $now=$clock.ElapsedMilliseconds
 $dx=($screenX-$script:pressPoint.X)*$script:pixelScale
 $dy=($screenY-$script:pressPoint.Y)*$script:pixelScale
 if(!$script:dragging){
  if($now-$script:pressedAt -lt 350 -and $dx*$dx+$dy*$dy -le 25){return}
  Start-FrogCarry
 }
 if(!$dragDriver.Move($screenX,$screenY)){
  $window.Left=$script:pressLeft+$dx
  $window.Top=$script:pressTop+$dy
 }
 $dt=[math]::Max(1.0,($now-$script:lastCarryTime))
 $target=[math]::Max(-.105,[math]::Min(.105,($script:lastCarryX-$window.Left)*.12/$dt))
 $script:sway+=($target-$script:sway)*(1-[math]::Exp(-$dt/95))
 $script:lastCarryX=$window.Left
 $script:lastCarryTime=$now
 Set-FrogCarryFrame (($now-$script:carryStart)/1000.0) $script:sway
}
function Stop-FrogHold([switch]$Released){
 if(!$script:holding){return}
 $script:holding=$false
 $holdTimer.Stop()
 if($Released -and $script:dragging -and $dragDriver.Release($script:pixelScale)){
  $script:glideStart=$clock.ElapsedMilliseconds
  $dragDriver.Animate($rig,$script:seatAmount)
  $glideTimer.Start()
 }
 $dragDriver.End()
 if($touch.IsMouseCaptured){$touch.ReleaseMouseCapture()}
 if(!$script:dragging){return}
 $script:dragging=$false
 $touch.ClearValue([Windows.FrameworkElement]::CursorProperty)
 $script:homeX=$window.Left
 Reset-FrogRest
 if($glideTimer.IsEnabled){return}
 Complete-FrogTilt
 # A slow placement gets just the small in-place landing bounce.
 $height=[math]::Min(1.0,($clock.ElapsedMilliseconds-$script:carryStart)/180.0)
 Start-FrogMotion $jump $offsetY @(0,($jump.Y-30*$height),112,0,218,(-9*$height),320,0)
 Start-FrogMotion $press $sy @(0,$press.ScaleY,140,(1-.075*$height),255,(1+.022*$height),410,1)
 Start-FrogMotion $press $sx @(0,$press.ScaleX,140,(1+.045*$height),255,(1-.012*$height),410,1)
}
$holdTimer.Add_Tick({
 if(!$touch.IsMouseCaptured){
  Stop-FrogHold
  return
 }
 if([Windows.Input.Mouse]::LeftButton -ne 'Pressed'){return}
 $pos=[Windows.Forms.Cursor]::Position
 Update-FrogHold $pos.X $pos.Y
})
function Start-FrogHold {
 param($sender,$e)
 if($script:holding){return}
 Stop-FrogGlide
 $script:strokeTime=-2000
 Stop-FrogWalk
 Stop-FrogCuriosity -EaseOut
 $script:walkAfter=0
 $script:down=$e.GetPosition($touch)
 $script:headLine=330+58*$script:seatAmount
 $script:pressPoint=[Windows.Forms.Cursor]::Position
 $script:pixelScale=[Windows.PresentationSource]::FromVisual($window).CompositionTarget.TransformFromDevice.M11
 $script:pressLeft=$window.Left
 $script:pressTop=$window.Top
 $script:pressedAt=$clock.ElapsedMilliseconds
 $script:holding=$touch.CaptureMouse()
 if($script:holding){$holdTimer.Start()}
}
$touch.Add_MouseLeftButtonDown({
 param($sender,$e)
 if(!$Test){Start-FrogHold $sender $e}
})
$touch.Add_MouseMove({
 if(!$script:holding -or $script:dragging){return}
 $pos=[Windows.Forms.Cursor]::Position
 Update-FrogHold $pos.X $pos.Y
})
$touch.Add_MouseLeftButtonUp({
 param($sender,$e)
 if(!$script:holding){return}
 $pos=[Windows.Forms.Cursor]::Position
 Update-FrogHold $pos.X $pos.Y
 $wasDrag=$script:dragging
 $up=$e.GetPosition($touch)
 Stop-FrogHold -Released
 if($wasDrag){return}
 if($script:down.Y -le $script:headLine -and $up.Y -le $script:headLine){Request-FrogTouch 'pat' $up.X}
 elseif($script:down.Y -gt $script:headLine -and $up.Y -gt $script:headLine -and $up.Y -lt 650 -and [math]::Abs($up.X-379) -lt 193){Request-FrogTouch 'tickle' $up.X}
})
$touch.Add_LostMouseCapture({Stop-FrogHold})
$window.Add_Deactivated({Stop-FrogHold})
$touch.Add_PreviewMouseRightButtonDown({Stop-FrogGlide;Stop-FrogHold})
$window.Add_Closed({Stop-FrogGlide;Stop-FrogHold})

