param([switch]$Test)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName PresentationFramework
Add-Type -AssemblyName System.Windows.Forms
[xml]$layout=@"
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
 Title="Milk Frog" WindowStyle="None" ResizeMode="NoResize" AllowsTransparency="True" Background="Transparent" Topmost="True" ShowInTaskbar="False" Width="232" Height="304">
 <Viewbox>
  <Canvas Width="580" Height="760">
   <Canvas x:Name="touch" Canvas.Left="-89" Width="758" Height="760">
    <Canvas.RenderTransform><TransformGroup>
     <ScaleTransform x:Name="press" CenterX="379" CenterY="715"/>
     <TranslateTransform x:Name="jump"/>
    </TransformGroup></Canvas.RenderTransform>
    <Canvas x:Name="frontLayer" Width="758" Height="760">
    <Canvas x:Name="body" Width="758" Height="760" Cursor="Hand">
     <Canvas.RenderTransform><ScaleTransform x:Name="breath" CenterX="379" CenterY="715"/></Canvas.RenderTransform>
     <Canvas x:Name="standing" Width="758" Height="760">
      <Canvas.RenderTransform><ScaleTransform x:Name="standingScale" CenterX="379" CenterY="715"/></Canvas.RenderTransform>
     <Canvas.Clip>
      <PathGeometry Figures="M379,74 C300,74 233,128 221,211 C210,285 218,308 184,363 C160,398 131,439 131,480 Q131,514 153,532 Q169,541 175,500 Q176,557 202,595 C215,622 207,691 216,705 C225,719 321,718 333,705 Q338,699 338,654 Q379,659 420,654 Q420,699 425,705 C437,718 533,719 542,705 C551,691 543,622 556,595 Q582,557 583,500 Q589,541 605,532 Q627,514 627,480 C627,439 598,398 574,363 C540,308 548,285 537,211 C525,128 458,74 379,74 Z"/>
     </Canvas.Clip>
     <Image x:Name="art" Width="2022" Height="778" RenderOptions.BitmapScalingMode="HighQuality"/>
     </Canvas>
     <Canvas x:Name="seated" Width="758" Height="760" Visibility="Collapsed">
      <Canvas.RenderTransform><ScaleTransform x:Name="seatScale" CenterX="379" CenterY="715"/></Canvas.RenderTransform>
      <Canvas.Clip>
       <PathGeometry Figures="M379,135 C275,135 235,219 225,305 C219,362 228,379 181,435 C147,478 127,514 132,546 Q136,574 166,577 L166,602 C141,637 154,699 190,708 Q255,724 289,686 Q379,691 469,686 Q503,724 568,708 C604,699 617,637 592,602 L592,577 Q622,574 626,546 C631,514 611,478 577,435 C530,379 539,362 533,305 C523,219 483,135 379,135 Z"/>
      </Canvas.Clip>
      <Image x:Name="sitArt" Canvas.Left="42" Canvas.Top="107" Width="677" Height="621" Stretch="Fill" RenderOptions.BitmapScalingMode="HighQuality"/>
     </Canvas>
     <Image x:Name="transition" Width="758" Height="760" Visibility="Collapsed" RenderOptions.BitmapScalingMode="HighQuality"/>
     <Canvas x:Name="eyes" Width="758" Height="300" IsHitTestVisible="False">
      
      <Canvas.Resources>
       <LinearGradientBrush x:Key="skin" StartPoint="0,0" EndPoint="0,1">
        <GradientStop Color="#00FEED90" Offset="0"/><GradientStop Color="#FFFEED90" Offset=".16"/>
        <GradientStop Color="#FFFFDF77" Offset=".84"/><GradientStop Color="#00FFDF77" Offset="1"/>
       </LinearGradientBrush>
             <RadialGradientBrush x:Key="soft">
        <GradientStop Color="Black" Offset=".71"/><GradientStop Color="#00000000" Offset="1"/>
       </RadialGradientBrush>
      </Canvas.Resources>
      <Ellipse Canvas.Left="226" Canvas.Top="126" Width="116" Height="148" Fill="{StaticResource skin}" OpacityMask="{StaticResource soft}"/>
      <Ellipse Canvas.Left="416" Canvas.Top="126" Width="116" Height="148" Fill="{StaticResource skin}" OpacityMask="{StaticResource soft}"/>
            <Canvas>
       <Canvas.Clip><RectangleGeometry Rect="220,135,318,130"><RectangleGeometry.Transform><ScaleTransform x:Name="lid" ScaleY="1" CenterY="200"/></RectangleGeometry.Transform></RectangleGeometry></Canvas.Clip>
       <Image x:Name="openEyes" Clip="M244,200 a40,46 16 1 0 80,0 a40,46 16 1 0 -80,0 M434,200 a40,46 -16 1 0 80,0 a40,46 -16 1 0 -80,0" Width="2022" Height="778" RenderOptions.BitmapScalingMode="HighQuality"/>
       <Canvas x:Name="gazeLayer" IsHitTestVisible="False">
        <Canvas.Resources>
         <RadialGradientBrush x:Key="irisGreen" Center=".5,.38" RadiusX=".58" RadiusY=".68">
          <GradientStop Color="#EEF48A" Offset="0"/>
          <GradientStop Color="#D6DF56" Offset=".78"/>
          <GradientStop Color="#AFB730" Offset="1"/>
         </RadialGradientBrush>
        </Canvas.Resources>
        <Ellipse Canvas.Left="252" Canvas.Top="163" Width="63" Height="76" Fill="{StaticResource irisGreen}" RenderTransformOrigin=".5,.5">
         <Ellipse.RenderTransform><RotateTransform Angle="16"/></Ellipse.RenderTransform>
        </Ellipse>
        <Ellipse Canvas.Left="443" Canvas.Top="163" Width="63" Height="76" Fill="{StaticResource irisGreen}" RenderTransformOrigin=".5,.5">
         <Ellipse.RenderTransform><RotateTransform Angle="-16"/></Ellipse.RenderTransform>
        </Ellipse>
        <Image x:Name="pupils" Width="2022" Height="778" RenderOptions.BitmapScalingMode="HighQuality">
         <Image.RenderTransform><TranslateTransform x:Name="look"/></Image.RenderTransform>
         <Image.Clip>
          <GeometryGroup>
           <EllipseGeometry Center="283.45,201.6" RadiusX="23.4" RadiusY="28.3">
            <EllipseGeometry.Transform><RotateTransform Angle="16.5" CenterX="283.45" CenterY="201.6"/></EllipseGeometry.Transform>
           </EllipseGeometry>
           <EllipseGeometry Center="474.7,201.7" RadiusX="23.4" RadiusY="28.3">
            <EllipseGeometry.Transform><RotateTransform Angle="-16" CenterX="474.7" CenterY="201.7"/></EllipseGeometry.Transform>
           </EllipseGeometry>
          </GeometryGroup>
         </Image.Clip>
        </Image>
       </Canvas>
      </Canvas>
      <Path x:Name="closed" Opacity="0" Fill="#412710" Data="M250,210 Q282,166 318,210 Q282,185 250,210 M440,210 Q476,166 508,210 Q476,185 440,210"/>
      <Path x:Name="sleepEyes" Opacity="0" Stroke="#5F401D" StrokeThickness="7" StrokeStartLineCap="Round" StrokeEndLineCap="Round" Data="M252,198 Q284,222 316,198 M442,198 Q474,222 506,198"/>
      <Canvas x:Name="protest" Opacity="0">
       <Path Stroke="#583619" StrokeThickness="7" StrokeLineJoin="Round" StrokeStartLineCap="Round" StrokeEndLineCap="Round" Data="M257,185 L309,201 257,219 M501,185 L449,201 501,219"/>
       <Ellipse Canvas.Left="287" Canvas.Top="243" Width="184" Height="74" OpacityMask="{StaticResource soft}">
        <Ellipse.Fill><LinearGradientBrush StartPoint="0,0" EndPoint="0,1"><GradientStop Color="#FFE680"/><GradientStop Color="#FFDE77" Offset="1"/></LinearGradientBrush></Ellipse.Fill>
       </Ellipse>
       <Path Fill="#653214" Data="M342,291 Q379,264 416,291 Q379,278 342,291"/>
      </Canvas>
      <Canvas x:Name="laugh" Opacity="0">
       <Path Fill="#703619" Data="M309,270 Q379,288 449,270 Q440,343 379,343 Q318,343 309,270"/>
       <Path Fill="#F39670" Data="M337,325 Q379,298 421,325 Q379,356 337,325"/>
      </Canvas>
     </Canvas>
    </Canvas>
    </Canvas>
    <Viewport3D x:Name="tiltPose" Width="758" Height="760" Visibility="Collapsed" Cursor="Hand">
     <Viewport3D.Camera>
      <OrthographicCamera Position="379,380,1000" LookDirection="0,0,-1" UpDirection="0,1,0" Width="758"/>
     </Viewport3D.Camera>
     <!-- White ambient light preserves the artwork's shading. Diffuse material
          writes coverage into the transparent desktop window's alpha channel. -->
     <ModelVisual3D>
      <ModelVisual3D.Content><AmbientLight Color="White"/></ModelVisual3D.Content>
     </ModelVisual3D>
     <ModelVisual3D>
      <ModelVisual3D.Content>
       <GeometryModel3D>
        <GeometryModel3D.Geometry><MeshGeometry3D x:Name="rig"/></GeometryModel3D.Geometry>
        <GeometryModel3D.Material>
         <DiffuseMaterial>
          <DiffuseMaterial.Brush>
           <VisualBrush x:Name="skinTexture" ViewboxUnits="Absolute" Viewbox="0,0,758,760" Stretch="Fill"/>
          </DiffuseMaterial.Brush>
         </DiffuseMaterial>
        </GeometryModel3D.Material>
       </GeometryModel3D>
      </ModelVisual3D.Content>
     </ModelVisual3D>
    </Viewport3D>
    <Canvas x:Name="sidePose" Visibility="Collapsed" Cursor="Hand" Width="758" Height="760">
     <Canvas.RenderTransform><ScaleTransform x:Name="face" CenterX="379"/></Canvas.RenderTransform>
     <Canvas.Resources>
      <PathGeometry x:Key="foot" Figures="M300,585 L458,585 L453,686 Q453,715 419,715 L339,715 Q305,715 305,686 Z"/>
     </Canvas.Resources>
     <Path Data="{StaticResource foot}">
      <Path.RenderTransform><TranslateTransform x:Name="farFoot"/></Path.RenderTransform>
      <Path.Fill><LinearGradientBrush StartPoint="0,0" EndPoint=".25,1"><GradientStop Color="#CD8428"/><GradientStop Color="#E8AF50" Offset="1"/></LinearGradientBrush></Path.Fill>
     </Path>
     <Path Data="{StaticResource foot}">
      <Path.RenderTransform><TranslateTransform x:Name="nearFoot"/></Path.RenderTransform>
      <Path.Fill><LinearGradientBrush StartPoint="0,0" EndPoint=".35,1"><GradientStop Color="#DA922E"/><GradientStop Color="#FDD972" Offset="1"/></LinearGradientBrush></Path.Fill>
     </Path>
     <Canvas>
      <Canvas.RenderTransform><TransformGroup>
       <RotateTransform x:Name="lean" CenterX="379" CenterY="600"/>
       <TranslateTransform x:Name="bob"/>
      </TransformGroup></Canvas.RenderTransform>
      <Image x:Name="sideArt" Canvas.Left="-628" Width="2022" Height="778" RenderOptions.BitmapScalingMode="HighQuality">
       <Image.Clip>
        <PathGeometry Figures="M1007,74 C905,74 834,158 827,279 L839,276 829,288 C830,317 860,341 850,364 C828,408 805,445 805,498 C805,592 895,658 1006,658 C1126,658 1208,599 1208,490 C1208,422 1173,374 1168,291 C1162,164 1126,74 1007,74 Z"/>
       </Image.Clip>
      </Image>
     </Canvas>
    </Canvas>
   </Canvas>
   <Path x:Name="littleHeart" Canvas.Left="190" Canvas.Top="91" IsHitTestVisible="False" Opacity="0" Fill="#FFA19D" Stroke="White" StrokeThickness="3" Data="M19,35 C-23,6 9,-8 19,6 C29,-8 61,6 19,35Z">
    <Path.RenderTransform><TranslateTransform x:Name="floatHeart"/></Path.RenderTransform>
   </Path>
   <Canvas x:Name="dream" IsHitTestVisible="False" Opacity="0">
    <Canvas.RenderTransform><TranslateTransform x:Name="drift"/></Canvas.RenderTransform>
    <Path Stroke="White" StrokeThickness="4" StrokeLineJoin="Round" Fill="#7885C4" Data="M392,121 l29,-5 1,8 -14,21 18,-3 1,9 -31,5 -1,-8 14,-21 -16,3Z M434,77 l39,-7 2,11 -19,29 24,-4 2,11 -42,7 -2,-10 20,-30 -22,4Z M486,21 l53,-9 2,14 -26,39 33,-6 2,15 -55,10 -3,-14 27,-39 -30,5Z"/>
   </Canvas>
   <Path x:Name="heart" Canvas.Left="362" Canvas.Top="67" IsHitTestVisible="False" Opacity="0" Fill="#FC7775" Stroke="White" StrokeThickness="3" Data="M27,49 C-33,9 13,-12 27,9 C41,-12 87,9 27,49Z">
    <Path.RenderTransform><TranslateTransform x:Name="rise"/></Path.RenderTransform>
   </Path>
  </Canvas>
 </Viewbox>
</Window>
"@
$window=[Windows.Markup.XamlReader]::Load([Xml.XmlNodeReader]::new($layout))
foreach($id in 'body','press','breath','lid','heart','rise','art','openEyes','closed','jump','sleepEyes','dream','drift','laugh'){
 Set-Variable -Name $id -Value $window.FindName($id)
}
$art.Source=[Windows.Media.Imaging.BitmapImage]::new([uri](Join-Path $PSScriptRoot 'milk-frog-turnaround-v2.png'))
$openEyes.Source=$art.Source
$window.FindName('pupils').Source=$art.Source
$look=$window.FindName('look')
$gazeLayer=$window.FindName('gazeLayer')
foreach($id in 'touch','sidePose','face','nearFoot','farFoot','sideArt','bob','lean'){
 Set-Variable -Name $id -Value $window.FindName($id)
}
$sideArt.Source=$art.Source
$tiltPose=$window.FindName('tiltPose')
$frontLayer=$window.FindName('frontLayer')
$rig=$window.FindName('rig')
$window.FindName('skinTexture').Visual=$body
$tiltPose.RenderTransform=$breath
$area=[Windows.SystemParameters]::WorkArea
$window.Left=$area.Right-$window.Width-36
$window.Top=$area.Bottom-$window.Height-12

# Timings in milliseconds. All transforms share the same foot anchor.
function Start-FrogMotion($target,$property,$points,[switch]$Loop){
 $motion=[Windows.Media.Animation.DoubleAnimationUsingKeyFrames]::new()
 for($i=0;$i -lt $points.Count;$i+=2){
  $frame=[Windows.Media.Animation.SplineDoubleKeyFrame]::new()
  $frame.Value=$points[$i+1]
  $frame.KeyTime=[Windows.Media.Animation.KeyTime]::FromTimeSpan([timespan]::FromMilliseconds($points[$i]))
  $frame.KeySpline=[Windows.Media.Animation.KeySpline]::new(.4,0,.35,1)
  $motion.KeyFrames.Add($frame) | Out-Null
 }
 if($Loop){$motion.RepeatBehavior=[Windows.Media.Animation.RepeatBehavior]::Forever}
 else{$motion.FillBehavior='Stop'}
 $target.BeginAnimation($property,$motion)
}
$sx=[Windows.Media.ScaleTransform]::ScaleXProperty
$sy=[Windows.Media.ScaleTransform]::ScaleYProperty
$clock=[Diagnostics.Stopwatch]::StartNew()
$script:busyUntil=0
$alpha=[Windows.UIElement]::OpacityProperty
$offsetY=[Windows.Media.TranslateTransform]::YProperty
$script:nextNap=45000
$script:napping=$false
function Reset-FrogRest {
 $script:hoverStart=-1
 Set-FrogTripDelay
 $script:nextNap=$clock.ElapsedMilliseconds+(Get-Random -Minimum 45000 -Maximum 85000)
 if(!$script:napping){return}
 $script:napping=$false
 $script:busyUntil=0
 foreach($part in $sleepEyes,$dream){
  Start-FrogMotion $part $alpha @(0,$part.Opacity,120,0)
 }
 Start-FrogMotion $lid $sy @(0,$lid.ScaleY,210,1)
 Start-FrogMotion $press $sy @(0,$press.ScaleY,280,1)
 Start-FrogMotion $press $sx @(0,$press.ScaleX,280,1)
}
function Invoke-FrogNap {
 if($clock.ElapsedMilliseconds -lt $script:busyUntil){return}
 Reset-FrogRest
 $script:napping=$true
 $script:busyUntil=$clock.ElapsedMilliseconds+5600
 Start-FrogMotion $lid $sy @(0,$lid.ScaleY,530,.35,860,.66,1450,0,4880,0,5330,1)
 Start-FrogMotion $sleepEyes $alpha @(0,0,1330,0,1460,1,4880,1,4990,0)
 Start-FrogMotion $press $sy @(0,1,650,.965,900,.985,1640,.875,2600,.903,3550,.875,4490,.903,4860,.88,5350,1.025,5600,1)
 Start-FrogMotion $press $sx @(0,1,1640,1.058,2600,1.04,3550,1.058,4490,1.04,4860,1.058,5350,.99,5600,1)
 Start-FrogMotion $dream $alpha @(0,0,1450,0,1920,1,2650,1,3000,0,3360,1,4380,1,4780,0)
 Start-FrogMotion $drift $offsetY @(0,0,1450,47,2990,0,3010,47,4780,0)
}
function Invoke-FrogTickle {
 Reset-FrogRest
 if($clock.ElapsedMilliseconds -lt $script:busyUntil){return}
 $script:busyUntil=$clock.ElapsedMilliseconds+1300
 Start-FrogMotion $lid $sy @(0,$lid.ScaleY,95,0,960,0,1130,1)
 Start-FrogMotion $closed $alpha @(0,0,65,0,100,1,960,1,1010,0)
 Start-FrogMotion $laugh $alpha @(0,0,125,1,895,1,1090,0)
 Start-FrogMotion $press $sy @(0,$press.ScaleY,155,.88,305,1.02,420,1,580,.89,740,1.01,830,1,965,.94,1150,1.012,1300,1)
 Start-FrogMotion $press $sx @(0,$press.ScaleX,155,1.07,305,.975,420,1,580,1.06,740,.985,830,1,965,1.035,1300,1)
 Start-FrogMotion $jump $offsetY @(0,0,220,0,305,-31,370,-40,440,-31,515,0,655,0,735,-21,790,-27,850,-21,915,0)
}
function Invoke-FrogPat {
 Reset-FrogRest
 if($clock.ElapsedMilliseconds -lt $script:busyUntil){return}
 $script:busyUntil=$clock.ElapsedMilliseconds+1050
 Start-FrogMotion $lid $sy @(0,$lid.ScaleY,110,0,715,0,860,1)
 Start-FrogMotion $closed ([Windows.UIElement]::OpacityProperty) @(0,0,80,0,110,1,715,1,760,0)
 Start-FrogMotion $press $sy @(0,$press.ScaleY,235,.91,535,.94,850,1.015,1050,1)
 Start-FrogMotion $press $sx @(0,$press.ScaleX,235,1.05,535,1.03,850,.994,1050,1)
 Start-FrogMotion $heart ([Windows.UIElement]::OpacityProperty) @(0,0,180,1,620,1,980,0)
 Start-FrogMotion $rise ([Windows.Media.TranslateTransform]::YProperty) @(0,34,980,-60)
}
function Request-FrogTouch([string]$kind,[double]$x=379){
 # Preserve the latest click through a change of stance, never stack repeats.
 $script:walkAfter=0
 if($postureTimer.IsEnabled){
  $script:pendingTouch=$kind
  $script:pendingX=$x
  return
 }
 if($responseTimer.IsEnabled){return}
 $now=$clock.ElapsedMilliseconds
 if($kind -ne $script:lastTouch -or $now-$script:lastTapTime -gt 1450){$script:tapCount=0}
 $script:lastTouch=$kind
 $script:lastTapTime=$now
 $script:tapCount++
 if(($kind -eq 'pat' -and $script:tapCount -ge 2) -or ($kind -eq 'tickle' -and $script:tapCount -ge 3)){
  Start-FrogResponse $kind $x
  return
 }
 if($kind -eq 'pat'){Invoke-FrogPat}
 elseif($kind -eq 'tickle'){Invoke-FrogTickle}
}
. "$PSScriptRoot\posture.ps1"
. "$PSScriptRoot\walk.ps1"
. "$PSScriptRoot\curiosity.ps1"
. "$PSScriptRoot\response.ps1"
$timer=[Windows.Threading.DispatcherTimer]::new()
$timer.Interval=[timespan]::FromSeconds(4)
$timer.Add_Tick({
 if($clock.ElapsedMilliseconds -ge $script:busyUntil){
 $script:napping=$false
 if($touch.IsMouseCaptured -or $menu.IsOpen -or $script:dragging -or $glideTimer.IsEnabled){return}
 if($clock.ElapsedMilliseconds -ge $script:nextNap){Invoke-FrogNap;return}
 Invoke-FrogStroll
 if($walkTimer.IsEnabled -or $postureTimer.IsEnabled){return}
 if($follow.IsChecked -and $clock.ElapsedMilliseconds -ge $script:nextGlance){Start-FrogCuriosity 'glance';return}
 Start-FrogMotion $lid $sy @(0,1,85,0,125,0,240,1)
 Start-FrogMotion $closed ([Windows.UIElement]::OpacityProperty) @(0,0,60,0,85,1,125,1,160,0)}
 $timer.Interval=[timespan]::FromMilliseconds((Get-Random -Minimum 2800 -Maximum 6100))
})
. "$PSScriptRoot\carry.ps1"
$menu=[Windows.Controls.ContextMenu]::new()
$napItem=[Windows.Controls.MenuItem]::new()
$napItem.Header='打个盹'
$napItem.Add_Click({Invoke-FrogNap})
[void]$menu.Items.Add($napItem)
$quit=[Windows.Controls.MenuItem]::new()
$quit.Header='退出奶蛙'
$quit.Add_Click({$window.Close()})
[void]$menu.Items.Add($quit)
$goLeft=[Windows.Controls.MenuItem]::new()
$goRight=[Windows.Controls.MenuItem]::new()
$goLeft.Header='往左走'
$goRight.Header='往右走'
$goLeft.Add_Click({Start-FrogWalk -1})
$goRight.Add_Click({Start-FrogWalk 1})
$menu.Items.Insert(0,$goLeft)
$menu.Items.Insert(1,$goRight)
$autoWalk=[Windows.Controls.MenuItem]::new()
$autoWalk.Header='自主散步'
$autoWalk.IsCheckable=$true
$autoWalk.Add_Checked({
 $script:homeX=$window.Left
 $script:nextTrip=$clock.ElapsedMilliseconds
})
$autoWalk.Add_Unchecked({
 if($walkTimer.IsEnabled -and $script:walk.auto){Stop-FrogWalk}
})
$menu.Items.Insert(2,$autoWalk)
$follow=[Windows.Controls.MenuItem]::new()
$follow.Header='视线跟随'
$follow.IsCheckable=$true
$menu.Items.Insert(3,$follow)
$tiltItem=[Windows.Controls.MenuItem]::new()
$tiltItem.Header='歪歪头'
$tiltItem.Add_Click({Reset-FrogRest;Start-FrogCuriosity 'tilt'})
$glanceItem=[Windows.Controls.MenuItem]::new()
$glanceItem.Header='左右张望'
$glanceItem.Add_Click({Reset-FrogRest;Start-FrogCuriosity 'glance'})
$menu.Items.Insert(4,$tiltItem)
$menu.Items.Insert(5,$glanceItem)
$seatItem=[Windows.Controls.MenuItem]::new()
$seatItem.Header='坐下'
$seatItem.Add_Click({Start-FrogPosture (!$script:sitting)})
$menu.Items.Insert(0,$seatItem)
# Use the same offset for both pupils. Saturate smoothly inside the eye rim.
function Update-FrogGaze([double]$dx,[double]$dy){
 if(!$follow.IsChecked -or $lid.ScaleY -lt .99 -or $sidePose.IsVisible -or
    $script:dragging -or $clock.ElapsedMilliseconds -lt $script:busyUntil){return}
 $length=[math]::Sqrt($dx*$dx+$dy*$dy+180*180)
 $x=7.3*$dx/$length
 $y=8.5*$dy/$length
 if([math]::Abs($look.X-$x)+[math]::Abs($look.Y-$y) -lt .06){return}
 $look.X+=.33*($x-$look.X)
 $look.Y+=.33*($y-$look.Y)
}
$gazeTimer=[Windows.Threading.DispatcherTimer]::new()
$gazeTimer.Interval=[timespan]::FromMilliseconds(40)
$gazeTimer.Add_Tick({
 if($script:holding -or $glideTimer.IsEnabled -or !$body.IsVisible -or $clock.ElapsedMilliseconds -lt $script:busyUntil){return}
 $cursor=[Windows.Forms.Cursor]::Position

 $point=$eyeLayer.PointFromScreen([Windows.Point]::new($cursor.X,$cursor.Y))
 Update-FrogStroke $point.X $point.Y
 if($responseTimer.IsEnabled){return}
 Update-FrogHover $point.X $point.Y
 Update-FrogGaze ($point.X-379) ($point.Y-201)
})
$follow.Add_Checked({
 $gazeLayer.Visibility='Visible'
 $gazeTimer.Start()
})
$follow.Add_Unchecked({
 $script:strokeTime=-2000
 $gazeTimer.Stop()
 $gazeLayer.Visibility='Collapsed'
 $look.X=0
 $look.Y=0
})
$follow.IsChecked=$true
$touch.Add_PreviewMouseRightButtonDown({$script:walkAfter=0;$script:pendingTouch='';Stop-FrogWalk;Stop-FrogCuriosity -EaseOut})
function Update-FrogMenu {
 $idle=$clock.ElapsedMilliseconds -ge $script:busyUntil
 $ready=!$postureTimer.IsEnabled -and ($script:napping -or $idle)
 $lo,$hi=Get-FrogRoom
 $goLeft.IsEnabled=$ready -and $window.Left -gt ($lo+1)
 $goRight.IsEnabled=$ready -and $window.Left -lt ($hi-1)
 $napItem.IsEnabled=$idle
 foreach($entry in $seatItem,$tiltItem,$glanceItem){$entry.IsEnabled=$ready}
}
$menuClock=[Windows.Threading.DispatcherTimer]::new()
$menuClock.Interval=[timespan]::FromMilliseconds(120)
$menuClock.Add_Tick({Update-FrogMenu})
$menu.Add_Opened({Update-FrogMenu;$menuClock.Start()})
$menu.Add_Closed({$menuClock.Stop()})
$touch.ContextMenu=$menu
$window.Add_KeyDown({if($_.Key -eq 'Escape'){$window.Close()}})
Start-FrogMotion $breath $sy @(0,1,1650,1.017,3600,1) -Loop
Start-FrogMotion $breath $sx @(0,1,1650,1.008,3600,1) -Loop
$timer.Start()
if($Test){
 $window.ShowActivated=$false

 $window.Show()
 $window.UpdateLayout()
 if(!$body.InputHitTest([Windows.Point]::new(380,200)) -or $body.InputHitTest([Windows.Point]::new(160,140))){throw 'hit test failed'}
 Invoke-FrogPat
 $until=$script:busyUntil
 Invoke-FrogPat
 if($until -ne $script:busyUntil){throw 'repeat pat'}
 $originTime=$until-1050
 foreach($ms in 380,1200,1580,2600,4600,5100,5900,6400,7150,9600,10250){
  while($clock.ElapsedMilliseconds -lt ($originTime+$ms)){
   $window.Dispatcher.Invoke([action]{},[Windows.Threading.DispatcherPriority]::Background)
   Start-Sleep -Milliseconds 15
  }
  # Time each action from its actual start even if a previous PNG took longer.
  if($ms -in 1200,2600,5100,6400,9600){$originTime=$clock.ElapsedMilliseconds-$ms}
  if($ms -eq 1200){Invoke-FrogTickle}
  if($ms -eq 1580 -and $laugh.Opacity -lt .9){throw 'tickle failed'}
  if($ms -eq 2600){
   if($jump.Y -ne 0 -or $laugh.Opacity -ne 0){throw 'jump reset failed'}
   Invoke-FrogNap
  }
  if($ms -eq 4600 -and $sleepEyes.Opacity -lt .9){throw 'nap failed'}
  if($ms -eq 5100){Invoke-FrogPat}
  if($ms -eq 5900 -and ($dream.Opacity -ne 0 -or $script:napping -or $heart.Opacity -eq 0)){throw 'wake failed'}
  if($ms -eq 6400){$initial=$window.Left; Start-FrogWalk -1}
  if($ms -eq 7150 -and ($sidePose.Visibility -ne 'Visible' -or $window.Left -ge $initial)){throw 'left failed'}
  if($ms -eq 9600){ if($walkTimer.IsEnabled){Update-FrogWalk}
   if($walkTimer.IsEnabled -or [math]::Abs($window.Left-$initial+240) -gt 1){throw 'stop failed'}
   Start-FrogWalk 1
  }
  if($ms -eq 10250){
   if($face.ScaleX -ne -1 -or !$walkTimer.IsEnabled){throw 'right failed'}
   Stop-FrogWalk
   Invoke-FrogPat
   if($body.Visibility -ne 'Visible' -or $script:busyUntil -le $clock.ElapsedMilliseconds){throw 'interrupt failed'}
  }
  "lid=$($lid.ScaleY) press=$($press.ScaleY)"
  $bmp=[Windows.Media.Imaging.RenderTargetBitmap]::new(464,608,192,192,[Windows.Media.PixelFormats]::Pbgra32)
  $bmp.Render($window.Content)
  $png=[Windows.Media.Imaging.PngBitmapEncoder]::new()
  $png.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($bmp))
  $stream=[IO.File]::Create("$env:TEMP\frog-preview-$ms.png")
  $png.Save($stream)
  $stream.Close()
  $stream.Name
 }
 $script:busyUntil=0
 $lo,$hi=Get-FrogRoom
 foreach($direction in -1,1){
  $edge=if($direction -eq 1){$hi}else{$lo}
  $window.Left=$edge-12*$direction
  Start-FrogWalk $direction
  $script:walk.start-=2000
  Update-FrogWalk
  if([math]::Abs($window.Left-$edge) -gt 1 -or $walkTimer.IsEnabled){throw 'edge failed'}
 }
 'Edge checks passed'
 $script:nextTrip=0
 Invoke-FrogStroll
 if($walkTimer.IsEnabled){throw 'walk enabled by default'}
 $autoWalk.IsChecked=$true
 $deadline=$script:nextNap
 $anchor=$window.Left
 foreach($i in 1..20){
  $script:nextTrip=0
  Invoke-FrogStroll
  if(!$walkTimer.IsEnabled){throw 'no stroll'}
  $script:walk.start-=3500
  Update-FrogWalk
  if($window.Left -gt $hi+1 -or [math]::Abs($window.Left-$anchor) -gt 241){throw 'stroll outside range'}
  if($script:nextNap -ne $deadline){throw 'nap postponed'}
 }
 $script:nextTrip=0
 $script:dragging=$true
 Invoke-FrogStroll
 if($walkTimer.IsEnabled){throw 'walk during drag'}
 $script:dragging=$false
 Invoke-FrogStroll
 $autoWalk.IsChecked=$false
 if($walkTimer.IsEnabled){throw 'toggle failed'}
 'Stroll checks passed'
 foreach($d in -1,1){
  foreach($i in 1..18){Update-FrogGaze (1000*$d) (-800*$d)}
  if($look.X*$d -lt 5 -or $look.Y*$d -gt -4){throw 'gaze direction'}
  $bmp=[Windows.Media.Imaging.RenderTargetBitmap]::new(464,608,192,192,[Windows.Media.PixelFormats]::Pbgra32)
  $bmp.Render($window.Content)
  $png=[Windows.Media.Imaging.PngBitmapEncoder]::new()
  $png.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($bmp))
  $stream=[IO.File]::Create("$env:TEMP\frog-gaze-$d.png")
  try{$png.Save($stream)}finally{$stream.Close()}
 }
 $before=$look.X
 Invoke-FrogNap
 Update-FrogGaze -500 0
 if($look.X -ne $before){throw 'gaze during nap'}
 $follow.IsChecked=$false
 if($gazeTimer.IsEnabled -or $look.X -ne 0 -or $look.Y -ne 0){throw 'gaze toggle'}
 'Gaze checks passed'
 Reset-FrogRest
 $follow.IsChecked=$true
 $script:hoverUsed=$false
 Update-FrogHover 300 200
 $script:hoverStart-=1200
 Update-FrogHover 300 200
 if($script:curious -ne 'tilt'){throw 'hover failed'}

 foreach($sample in 0,245,500,1510,2125){
 $script:curiousStart=$clock.ElapsedMilliseconds-$sample
 Update-FrogCuriosity
 $window.UpdateLayout()
 $bmp=[Windows.Media.Imaging.RenderTargetBitmap]::new(464,608,192,192,[Windows.Media.PixelFormats]::Pbgra32)
 $bmp.Render($window.Content)
 $png=[Windows.Media.Imaging.PngBitmapEncoder]::new()
 $png.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($bmp))
 $stream=[IO.File]::Create("$env:TEMP\frog-tilt-$sample.png")
 try{$png.Save($stream)}finally{$stream.Close()}
 foreach($probe in @(@(232,130,255),@(232,360,255),@(20,20,0))){
  $pixel=[byte[]]::new(4)
  $bmp.CopyPixels([Windows.Int32Rect]::new($probe[0],$probe[1],1,1),$pixel,4,0)
  if([math]::Abs([int]$pixel[3]-$probe[2]) -gt 1){throw "Tilt at $sample ms, pixel $probe has alpha $($pixel[3])"}
 }
 if($rig.Positions[$rig.Positions.Count-10].Y -ne 45){throw 'foot anchor moved'}
 if($sample -eq 500 -and $rig.Positions[15].X -ge -15){throw 'left tilt failed'}
 }
 if($frontLayer.Opacity -ne 1 -or $curiosityTimer.IsEnabled){throw 'tilt return failed'}
 Start-FrogCuriosity 'tilt' -1
 $script:curiousStart-=500
 Update-FrogCuriosity
 if($rig.Positions[15].X -le 15){throw 'right tilt failed'}
 Stop-FrogCuriosity
 if($tiltPose.IsVisible -or $frontLayer.Opacity -ne 1){throw 'interrupt failed'}
 Start-FrogCuriosity 'glance'
 foreach($delay in 460,1250,2020){
  while($clock.ElapsedMilliseconds-$script:curiousStart -lt $delay){
   $window.Dispatcher.Invoke([action]{},[Windows.Threading.DispatcherPriority]::Background)
   Start-Sleep -Milliseconds 15
  }
  if($curiosityTimer.IsEnabled){Update-FrogCuriosity}
  if(($delay -eq 460 -and $look.X -gt -6) -or ($delay -eq 1250 -and $look.X -lt 6)){throw "glance direction $delay $($look.X) $script:curious"}
 }
 if($curiosityTimer.IsEnabled -or !$body.IsVisible){throw 'idle restore'}
 'Curiosity checks passed'
 . "$PSScriptRoot\posture-test.ps1"
 . "$PSScriptRoot\carry-test.ps1"
 . "$PSScriptRoot\response-test.ps1"
 $window.Close()
}else{[void]$window.ShowDialog()}
$timer.Stop()
$walkTimer.Stop()
$gazeTimer.Stop()
$curiosityTimer.Stop()
$postureTimer.Stop()
$menuClock.Stop()
$returnTimer.Stop()
$holdTimer.Stop()
$responseTimer.Stop()





















