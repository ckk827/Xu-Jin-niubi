# Use the existing curiosity timer and live face. These actions never move the window.
$autoPlay=[Windows.Controls.MenuItem]::new()
$autoPlay.Header='自主互动'
$autoPlay.IsCheckable=$true
$script:nextPlayKind='stretch'
$autoPlay.Add_Checked({$script:nextPlay=$clock.ElapsedMilliseconds+4000})
$autoPlay.Add_Unchecked({
 if($script:curious -in 'stretch','wave'){Stop-FrogCuriosity}
})
$autoPlay.IsChecked=$true

function Get-FrogPointerOffset {
 $cursor=[Windows.Forms.Cursor]::Position
 $point=$window.PointFromScreen([Windows.Point]::new($cursor.X,$cursor.Y))
 return [Windows.Vector]::new(($point.X-$window.Width/2),($point.Y-$window.Height/2))
}
function Invoke-FrogPlay {
 $now=$clock.ElapsedMilliseconds
 if(!$autoPlay.IsChecked -or $now -lt $script:nextPlay -or $now -lt $script:busyUntil -or
    $script:holding -or $script:dragging -or $touch.IsMouseCaptured -or $menu.IsOpen -or
    $glideTimer.IsEnabled -or $returnTimer.IsEnabled -or $now+2400 -ge $script:nextNap -or
    ($script:autoSeated -and $now+2400 -ge $script:standAt)){return}
 $side=1
 if($follow.IsChecked -and (Get-FrogPointerOffset).X -lt 0){$side=-1}
 Start-FrogCuriosity $script:nextPlayKind $side
}
function Start-FrogGesture([int]$side){
 $script:gestureSide=$side
 $script:nextPlay=$clock.ElapsedMilliseconds+(Get-Random -Minimum 10000 -Maximum 15000)
 $script:nextPlayKind=if($script:curious -eq 'stretch'){'wave'}else{'stretch'}
 if($script:curious -eq 'stretch'){
  # Crouch, breathe in with both arms out, then relax.
  Start-FrogMotion $press $sy @(0,1,310,.954,990,1.06,1320,1.055,1940,.988,2240,1)
  Start-FrogMotion $press $sx @(0,1,310,1.024,990,.966,1320,.97,1940,1.008,2240,1)
  Start-FrogMotion $lid $sy @(0,1,250,0,1410,0,1750,1)
  Start-FrogMotion $closed $alpha @(0,0,190,0,250,1,1410,1,1530,0)
 }else{
  Start-FrogMotion $press $sy @(0,1,180,.974,410,1.02,740,1,1010,1.017,1510,1)
  [Windows.Controls.Canvas]::SetLeft($littleHeart,(269+160*$side))
  [Windows.Controls.Canvas]::SetTop($littleHeart,(94+55*$script:seatAmount))
  Start-FrogMotion $littleHeart $alpha @(0,0,280,0,520,1,1150,1,1620,0)
  Start-FrogMotion $floatHeart $offsetY @(0,48,280,48,1620,-48)
 }
 $rig.Positions=$dragDriver.Gesture(0,$script:seatAmount,$side,($script:curious -eq 'stretch'))
 $tiltPose.Visibility='Visible'
 $frontLayer.Opacity=0
}
function Stop-FrogGesture {
 Start-FrogMotion $press $sy @(0,$press.ScaleY,160,1)
 Start-FrogMotion $press $sx @(0,$press.ScaleX,160,1)
 Start-FrogMotion $lid $sy @(0,$lid.ScaleY,140,1)
 Start-FrogMotion $closed $alpha @(0,$closed.Opacity,100,0)
 Start-FrogMotion $littleHeart $alpha @(0,$littleHeart.Opacity,100,0)
}
