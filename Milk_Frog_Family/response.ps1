# Share the head/shoulder rig with curiosity; only one action owns it at a time.
$protest=$window.FindName('protest')
$littleHeart=$window.FindName('littleHeart')
$floatHeart=$window.FindName('floatHeart')
$script:tapCount=0
$script:lastTouch=''
$script:lastTapTime=0
$script:pendingX=379
$responseTimer=[Windows.Threading.DispatcherTimer]::new()
$responseTimer.Interval=[timespan]::FromMilliseconds(16)

# A pass across the head followed by a return stroke. Coordinates are local
# to the face so a seated frog uses the same gesture as a standing one.
$script:strokeTime=-2000
function Update-FrogStroke([double]$x,[double]$y){
 $now=$clock.ElapsedMilliseconds
 if($y -lt 80 -or $y -gt 223 -or !$standing.Clip.FillContains([Windows.Point]::new($x,$y)) -or
    $menu.IsOpen -or $script:holding -or $now -lt $script:busyUntil){
  $script:strokeTime=-2000
  return
 }
 if($now-$script:strokeTime -gt 800){
  $script:strokeTime=$now
  $script:strokeX=$x
  $script:strokeDir=0
  return
 }
 $dx=$x-$script:strokeX
 if(!$script:strokeDir){
  if([math]::Abs($dx) -lt 85){return}
  $script:strokeDir=[math]::Sign($dx)
  $script:strokeX=$x
  $script:strokeTime=$now
  $script:hoverStart=$now
 }elseif($dx*$script:strokeDir -gt 0){
  $script:strokeX=$x
 }elseif([math]::Abs($dx) -ge 85){
  $script:strokeTime=-2000
  Start-FrogResponse 'pat' $x
 }
}

function Stop-FrogResponse {
 if(!$responseTimer.IsEnabled){return}
 $responseTimer.Stop()
 Complete-FrogTilt
 $script:busyUntil=0
 foreach($part in $protest,$littleHeart){
  $part.BeginAnimation($alpha,$null)
 }
}
function Start-FrogResponse([string]$kind,[double]$x){
 if($script:dragging -or $walkTimer.IsEnabled -or $postureTimer.IsEnabled -or $curiosityTimer.IsEnabled){return}
 Reset-FrogRest
 Complete-FrogTilt
 $script:tapCount=0
 $script:responseStart=$clock.ElapsedMilliseconds
 $script:busyUntil=[long]::MaxValue
 $script:responseSide=if($x -lt 379){-1}else{1}
 $script:nextGlance=$script:responseStart+18000
 $script:hoverUsed=$true
 $script:snuggle=$kind -eq 'pat'
 # Take over from the current frame of the single-click reaction.
 Start-FrogMotion $jump $offsetY @(0,$jump.Y,145,0)
 Start-FrogMotion $laugh $alpha @(0,$laugh.Opacity,110,0)
 if($script:snuggle){
  $script:responseKeys=@(0,0,320,1,660,.26,980,.87,1230,.67,1630,0)
  Start-FrogMotion $lid $sy @(0,$lid.ScaleY,115,0,1240,0,1490,1)
  Start-FrogMotion $closed $alpha @(0,$closed.Opacity,115,1,1240,1,1320,0)
  Start-FrogMotion $press $sy @(0,$press.ScaleY,300,.952,640,1,970,.957,1450,1.006,1630,1)
  Start-FrogMotion $press $sx @(0,$press.ScaleX,310,1.025,640,1,980,1.022,1550,1)
  Start-FrogMotion $heart $alpha @(0,$heart.Opacity,180,1,580,1,920,0)
  Start-FrogMotion $rise $offsetY @(0,$rise.Y,930,-60)
  [Windows.Controls.Canvas]::SetLeft($littleHeart,(269+108*$script:responseSide))
  [Windows.Controls.Canvas]::SetTop($littleHeart,(85+55*$script:seatAmount))
  Start-FrogMotion $littleHeart $alpha @(0,0,300,0,500,1,1120,1,1440,0)
  Start-FrogMotion $floatHeart $offsetY @(0,48,300,48,1440,-70)
 }else{
  $script:responseKeys=@(0,0,235,-1,480,-.52,645,-.84,970,-.55,1370,0)
  Start-FrogMotion $heart $alpha @(0,$heart.Opacity,95,0)
  Start-FrogMotion $lid $sy @(0,$lid.ScaleY,110,0,885,0,1080,1)
  Start-FrogMotion $closed $alpha @(0,$closed.Opacity,85,0)
  Start-FrogMotion $protest $alpha @(0,0,85,0,155,1,890,1,970,0)
  Start-FrogMotion $press $sy @(0,$press.ScaleY,195,.92,400,.986,600,.953,1130,1.012,1370,1)
  Start-FrogMotion $press $sx @(0,$press.ScaleX,195,1.037,400,1,600,1.02,1260,1)
 }
 Set-FrogRig 0 0
 $tiltPose.Visibility='Visible'
 $frontLayer.Opacity=0
 $responseTimer.Start()
}
function Update-FrogResponse {
 $ms=$clock.ElapsedMilliseconds-$script:responseStart
 $keys=$script:responseKeys
 if($ms -ge $keys[-2]){Stop-FrogResponse;return}
 for($i=2;$ms -gt $keys[$i];$i+=2){}
 $t=($ms-$keys[$i-2])/($keys[$i]-$keys[$i-2])
 $bend=$script:responseSide*($keys[$i-1]+($keys[$i+1]-$keys[$i-1])*$t*$t*(3-2*$t))
 if($script:snuggle){Set-FrogRig (.145*$bend) (.048*$bend)}
 else{Set-FrogRig (.081*$bend) (.105*$bend)}
}
$responseTimer.Add_Tick({Update-FrogResponse})
