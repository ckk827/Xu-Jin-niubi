Wait-FrogSample 400
$work=Get-FrogWorkArea
$window.Left=$work.Left+($work.Width-$window.Width)/2
$window.Top=$work.Top+($work.Height-$window.Height)/2
$cx=$window.Left+$window.Width/2
$baseline=$window.Top+$window.Height*715/760
foreach($item in $sizeMenu.Items){
 $item.RaiseEvent([Windows.RoutedEventArgs]::new([Windows.Controls.MenuItem]::ClickEvent))
 Wait-FrogSample 100
 if(!$item.IsChecked -or @($sizeMenu.Items | Where-Object IsChecked).Count -ne 1){throw 'Size selection'}
 if([math]::Abs($window.ActualWidth-$baseWidth*$item.Tag/100) -gt 1 -or
    [math]::Abs($window.ActualHeight-$baseHeight*$item.Tag/100) -gt 1){throw 'Size mismatch'}
 if([math]::Abs($window.Left+$window.Width/2-$cx) -gt 2 -or
    [math]::Abs($window.Top+$window.Height*715/760-$baseline) -gt 2){throw 'Foot anchor drift'}
 foreach($y in 190,470){
  $point=$window.TranslatePoint([Windows.Point]::new(($window.Width/2),($window.Height*$y/760)),$touch)
  if([math]::Abs($point.X-379) -gt 4 -or [math]::Abs($point.Y-$y) -gt 4 -or !$touch.InputHitTest($point)){throw "Scaled hit test $($item.Tag) $y $point $($press.ScaleY)"}
 }
}
Set-FrogSize 50
Start-FrogWalk 1
if(!$walkTimer.IsEnabled -or $script:walk.stride -gt 20){throw 'Oversized step'}
$script:walk.start-=5500
Update-FrogWalk
$window.Left=$work.Right-$window.Width
$window.Top=$work.Bottom-$window.Height
Set-FrogSize 150
if($window.Left+$window.Width -gt $work.Right+1 -or $window.Top+$window.Height -gt $work.Bottom+1){throw 'Size clamp'}
Start-FrogPosture $true
Finish-TestPosture
Set-FrogSize 75
Test-FrogPress
$script:pressedAt-=400
Update-FrogHold 280 140
Set-FrogCarryFrame .4 0
if(!$script:dragging -or $script:seatAmount -ne 0 -or [math]::Abs($window.Left-$script:pressLeft+20*$script:pixelScale) -gt 1){throw 'Scaled carry'}
Stop-FrogHold
Wait-FrogSample 950
if(!$script:sitting -or $script:seatAmount -ne 1){throw 'Size lost seat'}
Set-FrogSize 100
'Size checks passed'

