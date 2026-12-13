$script:nextGlance=19000
$script:hoverStart=-1
$script:hoverUsed=$false
$script:curious=''
$curiosityTimer=[Windows.Threading.DispatcherTimer]::new()
$curiosityTimer.Interval=[timespan]::FromMilliseconds(16)
# Horizontal cross sections share a head pivot and a softer shoulder pivot.
# Triangles use the original live face, including the eye layers.
$rows=0,70,140,200,250,275,290,305,320,335,350,365,380,395,410,425,440,460,480,500,520,540,560,600,650,715,760
function Get-RigWeight($y,$top,$bottom){
 $t=[math]::Max(0.0,[math]::Min(1.0,($bottom-$y)/($bottom-$top)))
 return $t*$t*(3-2*$t)
}
$weights=foreach($y in $rows){
 $i=$rig.TextureCoordinates.Count
 for($col=0;$col -le 4;$col++){
  $rig.TextureCoordinates.Add([Windows.Point]::new(($col/4.0),($y/760.0)))
  if($i -gt 0 -and $col -lt 4){
   $p=$i+$col
   foreach($index in ($p-5),$p,($p-4),($p-4),$p,($p+1)){$rig.TriangleIndices.Add($index)}
  }
 }
 @{y=$y;head=(Get-RigWeight $y 285 445);shoulder=(Get-RigWeight $y 340 550)}
}
function Set-FrogRig([double]$headAngle,[double]$shoulderAngle){
 $vertices=[Windows.Media.Media3D.Point3DCollection]::new()
 foreach($row in $weights){
  $y=$row.y
  $a=$row.head*$headAngle
  $b=$row.shoulder*$shoulderAngle
  # Apply neck rotation, then carry the upper body with the shoulders.
  $cx=(342-$y)*[math]::Sin($a)
  $cy=342+($y-342)*[math]::Cos($a)
  $x0=379+$cx*[math]::Cos($b)+(450-$cy)*[math]::Sin($b)
  $y0=450+$cx*[math]::Sin($b)+($cy-450)*[math]::Cos($b)
  $dx=379*[math]::Cos($a+$b)
  $dy=379*[math]::Sin($a+$b)
  $vertices.Add([Windows.Media.Media3D.Point3D]::new(($x0-$dx),(760-$y0+$dy),0))
  $vertices.Add([Windows.Media.Media3D.Point3D]::new(($x0-$dx/2),(760-$y0+$dy/2),0))
  $vertices.Add([Windows.Media.Media3D.Point3D]::new($x0,(760-$y0),0))
  $vertices.Add([Windows.Media.Media3D.Point3D]::new(($x0+$dx/2),(760-$y0-$dy/2),0))
  $vertices.Add([Windows.Media.Media3D.Point3D]::new(($x0+$dx),(760-$y0-$dy),0))
 }
 $rig.Positions=$vertices
}
function Get-TiltCurve([double]$ms){
 # Time, angle relative to the peak. A small overshoot settles during the hold.
 $times=0,490,760,1230,1810,2040
 $values=0,1,.91,.94,-.025,0
 for($k=1;$k -lt $times.Count;$k++){
  if($ms -gt $times[$k]){continue}
  $u=[math]::Max(0.0,($ms-$times[$k-1])/($times[$k]-$times[$k-1]))
  return $values[$k-1]+($values[$k]-$values[$k-1])*$u*$u*(3-2*$u)
 }
 return 0
}
function Update-FrogHover([double]$x,[double]$y){
 if($menu.IsOpen -or $script:dragging -or $touch.IsMouseCaptured -or $y -gt 335 -or !$standing.Clip.FillContains([Windows.Point]::new($x,$y))){
  $script:hoverStart=-1
  $script:hoverUsed=$false
  return
 }
 if($script:hoverUsed){return}
 if($script:hoverStart -lt 0){$script:hoverStart=$clock.ElapsedMilliseconds}
 if($clock.ElapsedMilliseconds-$script:hoverStart -ge 1100){
  $direction=if($x -lt 379){1}else{-1}
  Start-FrogCuriosity 'tilt' $direction
 }
}
function Start-FrogCuriosity($kind,[int]$direction=1){
 if($clock.ElapsedMilliseconds -lt $script:busyUntil -or $curiosityTimer.IsEnabled){return}
 Complete-FrogTilt
 $script:napping=$false
 $script:curious=$kind
 $script:hoverUsed=$true
 $script:hoverStart=-1
 $script:curiousStart=$clock.ElapsedMilliseconds
 $script:busyUntil=[long]::MaxValue
 $script:nextGlance=$script:curiousStart+(Get-Random -Minimum 18000 -Maximum 34000)
 if($kind -eq 'tilt'){
  $script:tiltSign=-$direction
  $script:lastHead=0
  $script:lastShoulder=0
  Set-FrogRig 0 0
  $tiltPose.Visibility='Visible'
  $frontLayer.Opacity=0
 }else{
  $gazeLayer.Visibility='Visible'
  $script:startLookX=$look.X
  $script:startLookY=$look.Y
 }
 $curiosityTimer.Start()
}
$returnTimer=[Windows.Threading.DispatcherTimer]::new()
$returnTimer.Interval=[timespan]::FromMilliseconds(16)
function Complete-FrogTilt {
 $returnTimer.Stop()
 $tiltPose.Visibility='Collapsed'
 $frontLayer.Opacity=1
}
$returnTimer.Add_Tick({
 $t=($clock.ElapsedMilliseconds-$script:returnStart)/175.0
 if($t -ge 1){Complete-FrogTilt;return}
 $remaining=1-$t*$t*(3-2*$t)
 Set-FrogRig ($script:lastHead*$remaining) ($script:lastShoulder*$remaining)
})
function Stop-FrogCuriosity([switch]$EaseOut) {
 if(!$curiosityTimer.IsEnabled){return}
 $curiosityTimer.Stop()
 $script:busyUntil=0
 if($EaseOut -and $script:curious -eq 'tilt'){
  $script:returnStart=$clock.ElapsedMilliseconds
  $returnTimer.Start()
 }else{Complete-FrogTilt}
 if(!$follow.IsChecked -or (!$EaseOut -and $script:curious -eq 'glance')){
  $look.X=0
  $look.Y=0
 }
 if(!$follow.IsChecked){$gazeLayer.Visibility='Collapsed'}

 $script:curious=''
}
function Update-FrogCuriosity {
 $elapsed=$clock.ElapsedMilliseconds-$script:curiousStart
 if($script:curious -eq 'tilt'){
  $head=$script:tiltSign*.166*(Get-TiltCurve $elapsed)
  $shoulder=$script:tiltSign*.026*(Get-TiltCurve ($elapsed-80))
  $script:lastHead=$head
  $script:lastShoulder=$shoulder
  Set-FrogRig $head $shoulder
  if($elapsed -ge 2120){Stop-FrogCuriosity}
 }elseif($elapsed -ge 1880){Stop-FrogCuriosity}
 else{
  if($elapsed -lt 740){
   $t=[math]::Min(1.0,$elapsed/240.0)
   $ease=$t*$t*(3-2*$t)
   $look.X=$script:startLookX*(1-$ease)-7*$ease
   $look.Y=$script:startLookY*(1-$ease)-$ease
  }else{
   $t=[math]::Min(1.0,($elapsed-740)/340.0)
   $turn=2*$t*$t*(3-2*$t)-1
   $returning=[math]::Max(0.0,($elapsed-1580)/300.0)
   $look.Y=$turn*(1-$returning*$returning*(3-2*$returning))
   $look.X=7*$look.Y
  }
 }
}
$curiosityTimer.Add_Tick({Update-FrogCuriosity})



